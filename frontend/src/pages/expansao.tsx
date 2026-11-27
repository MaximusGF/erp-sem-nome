import { LinhaEtapas } from '../components/Fluxo'
import Icone from '../components/Icone'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, baixar, dataBR } from '../api'
import Modal from '../components/Modal'
import { Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'
import { PainelV10 } from './expansaoV10' // claude-2 — V10 pacote C3

/** Domínios de expansão (marketing, showroom, PLM, PMO, inovação, BPM e TI): telas montadas a partir das definições
 *  de cada entidade no servidor (campos, grades, estados, ações e regras). */
const X = '/expansao'

type Campo = { nome: string; rotulo: string; tipo: string; obrigatorio: boolean; opcoes: string[]; ref_tipo: string | null; minimo: number | null; maximo: number | null }
type Transicao = { acao: string; rotulo: string; de: string[]; para: string; permissao: string; exige_motivo: boolean; minimo_motivo: number; perigo: boolean; evento: string | null; campos: Campo[] }
type Meta = { tipo: string; dominio: string; dominio_nome: string; nome: string; descricao: string; regra: string; por_filial: boolean; estados: string[]; inicial: string; finais: string[]; editavel_em: string[] | null; campos: Campo[]; grades: { nome: string; rotulo: string; campos: Campo[]; editavel_em: string[] | null }[]; transicoes: Transicao[]; pode: Record<string, boolean> }

let cacheMeta: Promise<Meta[]> | null = null
function useMeta() {
  const [m, setM] = useState<Meta[] | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { (cacheMeta ??= api<Meta[]>(`${X}/meta`)).then(setM).catch(e => { cacheMeta = null; setErro(e.message) }) }, [])
  return { meta: m, erro }
}

const refs: Record<string, Promise<{ id: number; rotulo: string }[]>> = {}
function opcoesRef(c: Campo): Promise<{ id: number; rotulo: string }[]> {
  const chave = c.tipo === 'registro' ? `r:${c.ref_tipo}` : c.tipo
  if (!refs[chave]) {
    const lista = (r: any) => Array.isArray(r) ? r : r.itens ?? []
    refs[chave] = c.tipo === 'usuario' ? api<any[]>('/usuarios').then(l => l.filter(u => u.ativo !== false).map(u => ({ id: u.id, rotulo: u.nome })))
      : c.tipo === 'parceiro' ? api<any>('/cadastros/parceiros').then(r => lista(r).map((p: any) => ({ id: p.id, rotulo: p.nome })))
      : c.tipo === 'produto' ? api<any>('/cadastros/produtos').then(r => lista(r).map((p: any) => ({ id: p.id, rotulo: `${p.codigo} — ${p.descricao ?? p.nome ?? ''}` })))
      : c.tipo === 'filial' ? api<any[]>('/filiais').then(l => l.map(f => ({ id: f.id, rotulo: f.nome ?? f.razao_social ?? String(f.id) })))
      : api<any[]>(`${X}/${c.ref_tipo}/opcoes`).then(l => l.map(o => ({ id: o.id, rotulo: `${o.rotulo} (${rotuloCodigo(o.estado)})` })))
    refs[chave].catch(() => { delete refs[chave] })
  }
  return refs[chave]
}

function CampoRef({ c, valor, mudar, desabilitado }: { c: Campo; valor: any; mudar: (v: any) => void; desabilitado?: boolean }) {
  const [ops, setOps] = useState<{ id: number; rotulo: string }[]>([])
  useEffect(() => { opcoesRef(c).then(setOps).catch(() => setOps([])) }, [c])
  return <select disabled={desabilitado} value={valor ?? ''} onChange={e => mudar(Number(e.target.value) || null)}>
    <option value="">—</option>{ops.map(o => <option key={o.id} value={o.id}>{o.rotulo}</option>)}</select>
}

function Entrada({ c, valor, mudar, desabilitado }: { c: Campo; valor: any; mudar: (v: any) => void; desabilitado?: boolean }) {
  switch (c.tipo) {
    case 'textarea': return <textarea rows={3} disabled={desabilitado} value={valor ?? ''} onChange={e => mudar(e.target.value)} />
    case 'data': return <input type="date" disabled={desabilitado} value={valor ?? ''} onChange={e => mudar(e.target.value)} />
    case 'datahora': return <input type="datetime-local" disabled={desabilitado} value={(valor ?? '').slice(0, 16)} onChange={e => mudar(e.target.value)} />
    case 'inteiro': case 'decimal': return <input type="number" step={c.tipo === 'inteiro' ? 1 : 'any'} disabled={desabilitado} value={valor ?? ''}
      min={c.minimo ?? undefined} max={c.maximo ?? undefined} onChange={e => mudar(e.target.value === '' ? null : Number(e.target.value))} />
    case 'bool': return <input type="checkbox" disabled={desabilitado} checked={!!valor} onChange={e => mudar(e.target.checked)} />
    case 'opcao': return <select disabled={desabilitado} value={valor ?? ''} onChange={e => mudar(e.target.value || null)}><option value="">—</option>
      {c.opcoes.map(o => <option key={o} value={o}>{rotuloCodigo(o)}</option>)}</select>
    case 'lista': return <input disabled={desabilitado} value={(valor ?? []).join(', ')} placeholder="separe por vírgula"
      onChange={e => mudar(e.target.value.split(',').map(x => x.trim()).filter(Boolean))} />
    case 'usuario': case 'parceiro': case 'produto': case 'filial': case 'registro': return <CampoRef c={c} valor={valor} mudar={mudar} desabilitado={desabilitado} />
    default: return <input disabled={desabilitado} value={valor ?? ''} onChange={e => mudar(e.target.value)} />
  }
}

function Formulario({ campos, valores, mudar, desabilitado }: { campos: Campo[]; valores: any; mudar: (v: any) => void; desabilitado?: boolean }) {
  return <div className="form">{campos.map(c => <label key={c.nome} className={c.tipo === 'textarea' ? 'span4' : c.tipo === 'bool' ? 'check span2' : 'span2'}>
    {c.tipo === 'bool' && <Entrada c={c} valor={valores[c.nome]} mudar={v => mudar({ ...valores, [c.nome]: v })} desabilitado={desabilitado} />}
    {c.rotulo}{c.obrigatorio ? ' *' : ''}
    {c.tipo !== 'bool' && <Entrada c={c} valor={valores[c.nome]} mudar={v => mudar({ ...valores, [c.nome]: v })} desabilitado={desabilitado} />}
  </label>)}</div>
}

function mostrar(c: Campo, v: any) {
  if (v == null || v === '') return '—'
  if (c.tipo === 'bool') return v ? 'Sim' : 'Não'
  if (c.tipo === 'data') return dataBR(v)
  if (c.tipo === 'datahora') return new Date(v).toLocaleString('pt-BR')
  if (c.tipo === 'opcao') return rotuloCodigo(v)
  if (c.tipo === 'lista') return (v as string[]).join(', ')
  return String(v)
}

// ---- índice --------------------------------------------------------------------------------------------------------

export function IndiceExpansao() {
  const { meta, erro } = useMeta()
  const grupos = useMemo(() => {
    const g: Record<string, Meta[]> = {}
    for (const m of meta ?? []) (g[m.dominio_nome] ??= []).push(m)
    return g
  }, [meta])
  return (
    <>
      <div className="topo"><h1>Marketing, showroom, produtos, PMO, inovação, processos e TI</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {Object.entries(grupos).map(([dom, ents]) => <section key={dom}><h2>{dom}</h2>
        <div className="cards">{ents.map(e => <Link key={e.tipo} to={`/expansao/${e.tipo}`} className="card" style={{ textDecoration: 'none' }}>
          <strong>{e.nome}</strong><div className="muted">{e.descricao}</div></Link>)}</div></section>)}
    </>
  )
}

// ---- lista ----------------------------------------------------------------------------------------------------------

export function ListaExpansao() {
  const { tipo = '' } = useParams()
  const navegar = useNavigate()
  const { meta, erro: erroMeta } = useMeta()
  const e = meta?.find(m => m.tipo === tipo)
  const [estado, setEstado] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [novo, setNovo] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>(`${X}/${tipo}${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(x => setErro(x.message))
  }, [tipo, estado])
  useEffect(() => { carregar() }, [carregar])
  if (!e) return erroMeta || (meta && !e) ? <div className="erro">{erroMeta || 'Sem acesso a esta tela'}</div> : <div className="carregando">Carregando…</div>
  return (
    <>
      <div className="topo"><h1>{e.nome}</h1>{e.pode.incluir && <button className="primario" onClick={() => setNovo({})}>Novo</button>}</div>
      <p className="muted">{e.descricao}{e.regra && <><br /><strong>Regra:</strong> {e.regra}</>}</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><label>Situação<select value={estado} onChange={x => setEstado(x.target.value)}><option value="">Todas</option>
        {e.estados.map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label></div>
      <table><thead><tr><th>Número</th><th>Título</th><th>Situação</th><th>Responsável</th><th>Atualizado</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} style={{ cursor: 'pointer' }} onClick={() => navegar(`/expansao/${tipo}/${r.id}`)}>
          <td>{r.numero}</td><td>{r.titulo}</td><td><Situacao s={r.estado} /></td><td>{r.responsavel}</td><td>{r.atualizado_em ? new Date(r.atualizado_em).toLocaleString('pt-BR') : ''}</td></tr>)}
          {lista.length === 0 && <tr><td colSpan={5} className="vazio">Nenhum registro.</td></tr>}</tbody></table>
      {novo && <Modal titulo={`Novo — ${e.nome}`} onFechar={() => setNovo(null)} largo>
        {erro && <div className="erro">{erro}</div>}
        {e.por_filial && <label>Filial<CampoRef c={{ nome: 'filial', rotulo: 'Filial', tipo: 'filial', obrigatorio: true, opcoes: [], ref_tipo: null, minimo: null, maximo: null }}
          valor={novo._filial} mudar={v => setNovo({ ...novo, _filial: v })} /></label>}
        <Formulario campos={e.campos} valores={novo} mudar={setNovo} />
        <div className="botoes"><button className="primario" onClick={async () => {
          try { const { _filial, ...dados } = novo; const r = await api<any>(`${X}/${tipo}`, { body: { dados, filial_id: _filial ?? null } }); navegar(`/expansao/${tipo}/${r.id}`) }
          catch (x: any) { setErro(x.message) }
        }}>Criar</button></div>
      </Modal>}
    </>
  )
}

// ---- ficha ----------------------------------------------------------------------------------------------------------

/** Detalhe do histórico gravado como dicionário Python ({'nome': 'Ana', 'consentimento': True}) em texto legível. */
function detalheLegivel(d: string): string {
  const t = d.trim()
  if (!t.startsWith('{')) return d
  try {
    const obj = JSON.parse(t.replace(/'/g, '"').replace(/\bTrue\b/g, 'true').replace(/\bFalse\b/g, 'false').replace(/\bNone\b/g, 'null'))
    return Object.entries(obj).filter(([, v]) => v !== null && v !== '').map(([k, v]) =>
      `${rotuloCodigo(k)}: ${typeof v === 'boolean' ? (v ? 'sim' : 'não') : rotuloCodigo(String(v))}`).join(' · ')
  } catch { return d }
}

const vazio = (v: unknown) => v === null || v === undefined || v === '' || (Array.isArray(v) && v.length === 0)

export function FichaExpansao() {
  const { tipo = '', id } = useParams()
  const { meta } = useMeta()
  const e = meta?.find(m => m.tipo === tipo)
  const [r, setR] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [editando, setEditando] = useState<any | null>(null)
  const [acao, setAcao] = useState<{ t: Transicao; motivo: string; dados: any } | null>(null)
  const [item, setItem] = useState<{ grade: string; id?: number; dados: any } | null>(null)
  const carregar = useCallback(() => { api(`${X}/${tipo}/${id}`).then(setR).catch(x => setErro(x.message)) }, [tipo, id])
  useEffect(() => { carregar() }, [carregar])
  const exec = async (fn: () => Promise<any>, msg: string) => {
    try { setErro(''); setOk(''); const novo = await fn(); setR(novo); setOk(msg); return true } catch (x: any) { setErro(x.message); return false }
  }
  if (!e || !r) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const finalizado = e.finais.includes(r.estado)
  const editavel = e.pode.alterar && !finalizado && (e.editavel_em === null || e.editavel_em.includes(r.estado))
  const acoes = e.transicoes.filter(t => t.de.includes(r.estado) && e.pode[t.permissao])
  const CANCELA = /CANCEL|REJEIT|REPROV|ARQUIV|DESCART/
  const caminho = e.estados.filter(x => !CANCELA.test(x) || x === r.estado).map(x => ({ nome: rotuloCodigo(x), estados: [x] }))
  const extras = Object.entries(r.dados).filter(([k]) => !k.startsWith('_') && !e.campos.some(c => c.nome === k))
  const titulo = r.dados.titulo ?? r.dados.nome ?? r.dados.descricao
  const anexar = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const f = ev.target.files?.[0]; if (!f) return
    const form = new FormData(); form.append('arquivo', f)
    await exec(() => api(`${X}/${tipo}/${id}/anexos`, { form }), 'Anexo enviado.'); ev.target.value = ''
  }
  return (
    <>
      <div className="topo ficha-topo">
        <div className="ficha-titulo">
          <h1>{r.numero} <Situacao s={r.estado} /></h1>
          <p>{titulo && <strong>{String(titulo)}</strong>}{titulo && ' · '}<Link to={`/expansao/${tipo}`}>{e.nome}</Link></p>
        </div>
        <div className="botoes">
          {editavel && <button onClick={() => setEditando({ ...r.dados })}><Icone nome="editar" tamanho={16} /> Editar</button>}
          {acoes.map(t => <button key={t.acao} className={t.perigo ? 'perigo' : 'primario'} onClick={() => setAcao({ t, motivo: '', dados: {} })}>{t.rotulo}</button>)}
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}
      <LinhaEtapas etapas={caminho} estado={r.estado} encerrado={CANCELA.test(r.estado)} titulo={`Etapas de ${e.nome}`} />
      {e.regra && <p className="ficha-regra"><Icone nome="info" tamanho={16} /><span><strong>Regra</strong> {e.regra}</span></p>}

      <div className="ficha-layout">
        <div className="ficha-principal">
          <section className="ficha-bloco" aria-labelledby="exp-dados">
            <header><h2 id="exp-dados">Dados</h2></header>
            <dl className="ficha">
              {e.campos.map(c => <div key={c.nome} className={c.tipo === 'texto_longo' || c.tipo === 'texto' && String(r.dados[c.nome] ?? '').length > 80 ? 'largo' : ''}>
                <dt>{c.rotulo}</dt><dd>{c.tipo === 'registro' || ['usuario', 'parceiro', 'produto', 'filial'].includes(c.tipo)
                  ? <RotuloRef c={c} v={r.dados[c.nome]} /> : (vazio(r.dados[c.nome]) ? <span className="nada">—</span> : mostrar(c, r.dados[c.nome]))}</dd></div>)}
              {extras.map(([k, v]) => <div key={k}><dt>{rotuloCodigo(k)}</dt><dd className="num">{typeof v === 'boolean' ? (v ? 'Sim' : 'Não') : String(v)}</dd></div>)}
            </dl>
          </section>
          {e.grades.map(g => {
            const aceita = !finalizado && e.pode.alterar && (g.editavel_em === null || g.editavel_em.includes(r.estado))
            const linhas = r.grades[g.nome] ?? []
            return <section key={g.nome} className="ficha-bloco" aria-labelledby={`exp-${g.nome}`}>
              <header><h2 id={`exp-${g.nome}`}>{g.rotulo} <span className="contagem">{linhas.length}</span></h2>
                {aceita && <button className="pequeno" onClick={() => setItem({ grade: g.nome, dados: {} })}><Icone nome="mais" tamanho={14} /> Adicionar</button>}</header>
              {linhas.length === 0 ? <p className="ficha-vazio">Nenhum item ainda.{aceita ? ' Use "Adicionar" para incluir o primeiro.' : ''}</p>
                : <div className="tabela"><table><thead><tr>{g.campos.map(c => <th key={c.nome}>{c.rotulo}</th>)}{aceita && <th><span className="sr-only">Ações</span></th>}</tr></thead>
                  <tbody>{linhas.map((it: any) => <tr key={it.id}>{g.campos.map(c => <td key={c.nome}>{['registro', 'usuario', 'parceiro', 'produto', 'filial'].includes(c.tipo)
                    ? <RotuloRef c={c} v={it[c.nome]} /> : (vazio(it[c.nome]) ? <span className="nada">—</span> : mostrar(c, it[c.nome]))}</td>)}
                    {aceita && <td className="acoes"><button className="pequeno" onClick={() => setItem({ grade: g.nome, id: it.id, dados: it })}>Editar</button></td>}</tr>)}</tbody></table></div>}
            </section>
          })}
        </div>

        <aside className="ficha-lateral">
          <PainelV10 tipo={tipo} r={r} recarregar={carregar} /> {/* claude-2 — V10 pacote C3 */}
          <section className="ficha-bloco" aria-labelledby="exp-pessoas">
            <header><h2 id="exp-pessoas">Pessoas</h2></header>
            <dl className="ficha ficha-compacta">
              <div><dt>Responsável</dt><dd>{r.responsavel ?? <span className="nada">—</span>}</dd></div>
              <div><dt>Criado por</dt><dd>{r.criado_por ?? <span className="nada">—</span>}</dd></div>
            </dl>
          </section>
          <section className="ficha-bloco" aria-labelledby="exp-anexos">
            <header><h2 id="exp-anexos">Anexos <span className="contagem">{r.anexos.length}</span></h2>
              {(editavel || (!finalizado && e.pode.alterar)) && <label className="botao pequeno"><Icone nome="anexo" tamanho={14} /> Anexar<input type="file" className="sr-only" onChange={anexar} /></label>}</header>
            {r.anexos.length === 0 ? <p className="ficha-vazio">Nenhum arquivo.</p> : <ul className="ficha-anexos">{r.anexos.map((a: any) => <li key={a.id}>
              <a href="#" onClick={ev => { ev.preventDefault(); baixar(`${X}/anexos/${a.id}/arquivo`, { nome: a.nome }) }}>{a.nome}</a>
              <small>{a.enviado_por} · {new Date(a.enviado_em).toLocaleString('pt-BR')} · <code title={a.sha256}>{a.sha256.slice(0, 12)}</code></small></li>)}</ul>}
          </section>
          <section className="ficha-bloco" aria-labelledby="exp-hist">
            <header><h2 id="exp-hist">Histórico</h2></header>
            <ol className="linha-do-tempo">{[...r.eventos].reverse().map((x: any, k: number) => <li key={k}>
              <strong>{rotuloCodigo(x.acao)}</strong>{x.de || x.para ? <span className="muted"> · {x.de ? `${rotuloCodigo(x.de)} → ` : ''}{rotuloCodigo(x.para ?? '')}</span> : null}
              <div className="muted">{x.usuario ?? 'Sistema'} · {new Date(x.em).toLocaleString('pt-BR')}</div>
              {x.detalhe && <div className="detalhe">{detalheLegivel(x.detalhe)}</div>}</li>)}</ol>
          </section>
        </aside>
      </div>

      {editando && <Modal titulo={`Editar ${r.numero}`} onFechar={() => setEditando(null)} largo>
        <Formulario campos={e.campos} valores={editando} mudar={setEditando} />
        <div className="botoes"><button className="primario" onClick={async () => {
          if (await exec(() => api(`${X}/${tipo}/${id}`, { method: 'PUT', body: { dados: editando, versao: r.versao } }), 'Salvo.')) setEditando(null)
        }}>Salvar</button></div>
      </Modal>}
      {acao && <Modal titulo={acao.t.rotulo} onFechar={() => setAcao(null)}>
        <p className="muted">{rotuloCodigo(r.estado)} → {rotuloCodigo(acao.t.para)}{acao.t.evento && ` · avisa outros setores (${acao.t.evento})`}</p>
        {acao.t.campos.length > 0 && <Formulario campos={acao.t.campos} valores={acao.dados} mudar={d => setAcao({ ...acao, dados: d })} />}
        {acao.t.exige_motivo && <label>Motivo (mínimo {acao.t.minimo_motivo} caracteres)<textarea rows={3} value={acao.motivo} onChange={ev => setAcao({ ...acao, motivo: ev.target.value })} /></label>}
        <div className="botoes"><button className={acao.t.perigo ? 'perigo' : 'primario'} onClick={async () => {
          if (await exec(() => api(`${X}/${tipo}/${id}/acoes/${acao.t.acao}`, { body: { versao: r.versao, motivo: acao.motivo || null, dados: acao.dados } }), `${acao.t.rotulo}: feito.`)) setAcao(null)
        }}>Confirmar</button></div>
      </Modal>}
      {item && (() => { const g = e.grades.find(x => x.nome === item.grade)!; return <Modal titulo={`${g.rotulo} — ${item.id ? 'editar' : 'novo item'}`} onFechar={() => setItem(null)} largo>
        <Formulario campos={g.campos} valores={item.dados} mudar={d => setItem({ ...item, dados: d })} />
        <div className="botoes"><button className="primario" onClick={async () => {
          const { id: _x, ...dados } = item.dados
          const rota = item.id ? `${X}/${tipo}/${id}/itens/${item.id}` : `${X}/${tipo}/${id}/itens/${item.grade}`
          if (await exec(() => api(rota, { method: item.id ? 'PUT' : 'POST', body: { dados, versao: r.versao } }), 'Item salvo.')) setItem(null)
        }}>Salvar</button></div>
      </Modal> })()}
    </>
  )
}

function RotuloRef({ c, v }: { c: Campo; v: any }) {
  const [txt, setTxt] = useState<string>(v == null ? '—' : String(v))
  useEffect(() => { if (v != null) opcoesRef(c).then(l => setTxt(l.find(o => o.id === v)?.rotulo ?? String(v))).catch(() => {}) }, [c, v])
  return c.tipo === 'registro' && v ? <Link to={`/expansao/${c.ref_tipo}/${v}`}>{txt}</Link> : <>{txt}</>
}
