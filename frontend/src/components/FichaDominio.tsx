// Ficha genérica de domínio: lista com filtros, formulário por abas (contrato de campos do Atlas), grades editáveis,
// detalhe do registro e ações de estado com confirmação. Usada por Contratos e jurídico.
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, num } from '../api'
import Modal from './Modal'
import { confirmar } from './Dialogo'
import { rotuloCodigo } from '../rotulos'

export type Campo = {
  k: string; r: string
  t?: 'texto' | 'num' | 'moeda' | 'data' | 'datahora' | 'area' | 'check' | 'lista' | 'ref'
  op?: string[]; ref?: string; span?: 2 | 3 | 4; ro?: boolean
}
export type Grade = { k: string; r: string; campos: Campo[]; novo: Record<string, any> }
export type Aba = { t: string; campos?: Campo[]; grade?: Grade }
export type Coluna = { r: string; v: (x: any) => React.ReactNode; num?: boolean }
export type Acao = {
  r: string; url: (x: any) => string; quando?: (x: any) => boolean; campos?: Campo[]; grade?: Grade
  inicial?: (x: any) => Record<string, any>; confirma?: string; perigo?: boolean; metodo?: 'POST' | 'PUT'
}

const VERDE = ['VIGENTE', 'APROVADO', 'APROVADA', 'CUMPRIDA', 'FATURADA', 'APLICADO', 'APLICADA', 'ATIVA', 'EFETIVADA', 'REALIZADA', 'CUMPRIDO', 'RESOLVIDO']
const VERMELHO = ['CANCELADO', 'CANCELADA', 'RESCINDIDO', 'DESCUMPRIDA', 'EXECUTADA', 'VENCIDA', 'REVOGADA', 'PERDIDO', 'REPROVADO']
export const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${VERDE.includes(s) ? 'FATURADO' : VERMELHO.includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
export const Kpi = ({ rotulo, valor, alerta }: { rotulo: string; valor: any; alerta?: boolean }) =>
  <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{rotulo}</div><div className="valor">{valor}</div></div>

const ROTULO = (i: any) => i.numero_interno ? `${i.numero_interno} — ${i.contraparte ?? i.objeto ?? ''}`
  : i.codigo ? `${i.codigo} ${i.descricao ?? i.nome ?? ''}` : i.nome ?? i.descricao ?? i.numero_cnj ?? String(i.id)

/** Carrega as listas auxiliares (selects) uma vez por tela. */
export function useRefs(urls: Record<string, string>) {
  const [refs, setRefs] = useState<Record<string, any[]>>({})
  useEffect(() => {
    Object.entries(urls).forEach(([k, u]) => api<any[]>(u).then(v => setRefs(a => ({ ...a, [k]: Array.isArray(v) ? v : [] }))).catch(() => undefined))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return refs
}

export function Entrada({ c, v, set, refs }: { c: Campo; v: any; set: (v: any) => void; refs: Record<string, any[]> }) {
  if (c.t === 'check') return <input type="checkbox" checked={!!v} disabled={c.ro} onChange={e => set(e.target.checked)} />
  if (c.t === 'area') return <textarea rows={3} value={v ?? ''} disabled={c.ro} onChange={e => set(e.target.value)} />
  if (c.t === 'lista') return <select value={v ?? ''} disabled={c.ro} onChange={e => set(e.target.value || null)}>
    <option value="">—</option>{c.op?.map(o => <option key={o}>{o}</option>)}</select>
  if (c.t === 'ref') return <select value={v ?? ''} disabled={c.ro} onChange={e => set(e.target.value ? Number(e.target.value) : null)}>
    <option value="">—</option>{(refs[c.ref ?? ''] ?? []).map(i => <option key={i.id} value={i.id}>{ROTULO(i)}</option>)}</select>
  const tipo = c.t === 'num' || c.t === 'moeda' ? 'number' : c.t === 'data' ? 'date' : c.t === 'datahora' ? 'datetime-local' : 'text'
  return <input type={tipo} step={c.t === 'moeda' ? '0.01' : 'any'} value={v ?? ''} disabled={c.ro} onChange={e => set(e.target.value)} />
}

function limpo(campos: Campo[], obj: any) {
  const r: any = { ...obj }
  campos.forEach(c => {
    const v = r[c.k]
    if (v === '' || v === undefined) r[c.k] = c.t === 'check' ? false : null
    else if ((c.t === 'num' || c.t === 'moeda') && v !== null) r[c.k] = Number(v)
  })
  return r
}

export function preparar(abas: Aba[], form: any) {
  let r: any = limpo(abas.flatMap(a => a.campos ?? []), form)
  abas.forEach(a => { if (a.grade) r[a.grade.k] = (form[a.grade.k] ?? []).map((l: any) => limpo(a.grade!.campos, l)) })
  return r
}

export function Campos({ campos, obj, set, refs }: { campos: Campo[]; obj: any; set: (o: any) => void; refs: Record<string, any[]> }) {
  return <div className="form">{campos.map(c => c.t === 'check'
    ? <label key={c.k} className="check"><Entrada c={c} v={obj[c.k]} refs={refs} set={v => set({ ...obj, [c.k]: v })} />{c.r}</label>
    : <label key={c.k} className={c.span ? `span${c.span}` : c.t === 'area' ? 'span4' : ''}>{c.r}
      <Entrada c={c} v={obj[c.k]} refs={refs} set={v => set({ ...obj, [c.k]: v })} /></label>)}</div>
}

export function GradeEditavel({ g, linhas, set, refs }: { g: Grade; linhas: any[]; set: (l: any[]) => void; refs: Record<string, any[]> }) {
  const alt = (i: number, k: string, v: any) => set(linhas.map((l, j) => (j === i ? { ...l, [k]: v } : l)))
  return <>
    <div className="tabela"><table>
      <thead><tr>{g.campos.map(c => <th key={c.k}>{c.r}</th>)}<th /></tr></thead>
      <tbody>{linhas.map((l, i) => <tr key={i}>{g.campos.map(c => <td key={c.k}><Entrada c={c} v={l[c.k]} refs={refs} set={v => alt(i, c.k, v)} /></td>)}
        <td><button type="button" className="pequeno" onClick={() => set(linhas.filter((_, j) => j !== i))}>×</button></td></tr>)}</tbody>
    </table>{linhas.length === 0 && <div className="vazio">Nenhuma linha.</div>}</div>
    <div className="botoes"><button type="button" onClick={() => set([...linhas, { ...g.novo }])}>Adicionar linha</button></div>
  </>
}

/** Valor formatado para listas: datas e moeda. */
export const fmt = {
  data: (s?: string | null) => (s ? dataBR(s) : '—'),
  moeda: (v?: number | null) => (v == null ? '—' : brl(v)),
  pct: (v?: number | null) => (v == null ? '—' : `${num(v, 2)}%`),
}

type Props = {
  titulo: string; base: string; colunas: Coluna[]; abas?: Aba[]; novo?: () => any; editavel?: (x: any) => boolean
  acoes?: Acao[]; filtros?: Campo[]; refs?: Record<string, any[]>; detalhe?: (x: any, recarregar: () => void, setErro: (m: string) => void) => React.ReactNode
  paraForm?: (x: any) => any; extraQuery?: string; topo?: React.ReactNode; semDetalhe?: boolean
}

export default function FichaDominio(p: Props) {
  const refs = p.refs ?? {}
  const [lista, setLista] = useState<any[]>([])
  const [filtro, setFiltro] = useState<any>({})
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [aba, setAba] = useState(0)
  const [acao, setAcao] = useState<{ a: Acao; x: any; v: any } | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const q = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v !== '' && v != null).map(([k, v]) => [k, String(v)]))
    api<any[]>(`${p.base}?${q}${p.extraQuery ?? ''}`).then(setLista).catch(e => setErro(e.message))
  }, [filtro, p.base, p.extraQuery])
  useEffect(carregar, [carregar])
  const abrir = (x: any) => api(`${p.base}/${x.id}`).then(setSel).catch(e => setErro(e.message))
  const recarregar = () => { carregar(); if (sel) abrir(sel) }
  const salvar = async () => {
    try {
      setErro('')
      const body = preparar(p.abas ?? [], form)
      const r = await api(form.id ? `${p.base}/${form.id}` : p.base, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); carregar(); setSel(r)
    } catch (e: any) { setErro(e.message) }
  }
  const executar = async () => {
    if (!acao) return
    if (acao.a.confirma && !(await confirmar(acao.a.confirma))) return
    try {
      setErro('')
      const campos = acao.a.campos ?? []
      let body: any = campos.length || acao.a.grade ? limpo(campos, acao.v) : undefined
      if (acao.a.grade) body[acao.a.grade.k] = (acao.v[acao.a.grade.k] ?? []).map((l: any) => limpo(acao.a.grade!.campos, l))
      const r: any = await api(acao.a.url(acao.x), { method: acao.a.metodo ?? 'POST', body: body ?? {} })
      setAcao(null); carregar()
      if (!p.semDetalhe) { if (r && r.id === acao.x.id) setSel(r); else abrir(acao.x) }
    } catch (e: any) { setErro(e.message) }
  }
  const iniciarAcao = async (a: Acao, x: any) => {
    if (!a.campos && !a.grade) {
      if (a.confirma && !(await confirmar(a.confirma))) return
      api(a.url(x), { method: a.metodo ?? 'POST', body: {} }).then((r: any) => { carregar(); if (!p.semDetalhe) { if (r && r.id === x.id) setSel(r); else abrir(x) } })
        .catch(e => setErro(e.message))
      return
    }
    setAcao({ a, x, v: a.inicial ? a.inicial(x) : {} })
  }
  const abas = p.abas ?? []
  const editar = (x: any) => { setAba(0); setForm(p.paraForm ? p.paraForm(x) : { ...x }) }
  return (
    <>
      <div className="topo"><h1>{p.titulo}</h1>{p.novo && abas.length > 0 && <button className="primario" onClick={() => { setAba(0); setForm(p.novo!()) }}>Novo</button>}</div>
      {erro && <div className="erro">{erro}</div>}
      {p.topo}
      {p.filtros && <div className="filtros">{p.filtros.map(c => <label key={c.k}>{c.r}<Entrada c={c} v={filtro[c.k]} refs={refs} set={v => setFiltro({ ...filtro, [c.k]: v })} /></label>)}</div>}
      <div className="tabela"><table>
        <thead><tr>{p.colunas.map(c => <th key={c.r} className={c.num ? 'num' : ''}>{c.r}</th>)}<th /></tr></thead>
        <tbody>{lista.map(x => <tr key={x.id} className={`clicavel${sel?.id === x.id ? ' selecionada' : ''}`} onClick={() => !p.semDetalhe && abrir(x)}>
          {p.colunas.map(c => <td key={c.r} className={c.num ? 'num' : ''}>{c.v(x)}</td>)}
          <td onClick={e => e.stopPropagation()}>
            {abas.length > 0 && (!p.editavel || p.editavel(x)) && <button className="pequeno" onClick={() => api(`${p.base}/${x.id}`).then(editar).catch(e => setErro(e.message))}>Editar</button>}
            {(p.acoes ?? []).filter(a => !a.quando || a.quando(x)).map(a =>
              <button key={a.r} className={`pequeno${a.perigo ? ' perigo' : ''}`} onClick={() => iniciarAcao(a, x)}>{a.r}</button>)}
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum registro.</div>}</div>

      {sel && !p.semDetalhe && p.detalhe && <div className="card" style={{ marginTop: 16 }}>
        <div className="botoes" style={{ justifyContent: 'space-between', marginTop: 0 }}><strong>Detalhe</strong>
          <button className="pequeno" onClick={() => setSel(null)}>Fechar</button></div>
        {p.detalhe(sel, recarregar, setErro)}
      </div>}

      {form && <Modal titulo={form.id ? `Alterar ${p.titulo.toLowerCase()}` : `Novo — ${p.titulo.toLowerCase()}`} onFechar={() => setForm(null)} largo>
        {erro && <div className="erro">{erro}</div>}
        <div className="abas">{abas.map((a, i) => <button key={a.t} className={aba === i ? 'ativa' : ''} onClick={() => setAba(i)}>{a.t}</button>)}</div>
        {abas[aba]?.campos && <Campos campos={abas[aba].campos!} obj={form} set={setForm} refs={refs} />}
        {abas[aba]?.grade && <GradeEditavel g={abas[aba].grade!} linhas={form[abas[aba].grade!.k] ?? []} refs={refs}
          set={l => setForm({ ...form, [abas[aba].grade!.k]: l })} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}

      {acao && <Modal titulo={acao.a.r} onFechar={() => setAcao(null)}>
        {erro && <div className="erro">{erro}</div>}
        {acao.a.campos && <Campos campos={acao.a.campos} obj={acao.v} set={v => setAcao({ ...acao, v })} refs={refs} />}
        {acao.a.grade && <><h3>{acao.a.grade.r}</h3><GradeEditavel g={acao.a.grade} linhas={acao.v[acao.a.grade.k] ?? []} refs={refs}
          set={l => setAcao({ ...acao, v: { ...acao.v, [acao.a.grade!.k]: l } })} /></>}
        <div className="botoes"><button onClick={() => setAcao(null)}>Cancelar</button>
          <button className={acao.a.perigo ? 'perigo' : 'primario'} onClick={executar}>Confirmar</button></div>
      </Modal>}
    </>
  )
}
