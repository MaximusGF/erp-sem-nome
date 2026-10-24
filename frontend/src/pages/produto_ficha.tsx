import { useEffect, useState } from 'react'
import { api } from '../api'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}

/** Ficha técnica e variantes do produto (ERP-0027): o catálogo do portal mostra o que se cadastra aqui. */
export default function FichaTecnicaProdutos() {
  const [produtos, setProdutos] = useState<any[]>([])
  const [id, setId] = useState('')
  const [ficha, setFicha] = useState<any | null>(null)
  const [linhas, setLinhas] = useState<any[]>([])
  const [variante, setVariante] = useState<{ produto_id: string; atributos: string }>({ produto_id: '', atributos: '' })
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  useEffect(() => { api<any[]>('/cadastros/produtos').then(setProdutos).catch(e => setErro(e.message)) }, [])
  const carregar = (pid: string) => {
    setId(pid); setFicha(null)
    if (pid) api(`/cadastros/produtos/${pid}/ficha-tecnica`).then((f: any) => { setFicha(f); setLinhas(f.ficha.map((a: any) => ({ ...a, grupo: a.grupo ?? '', unidade: a.unidade ?? '' }))) }).catch(e => setErro(e.message))
  }
  const nome = (pid: number) => { const p = produtos.find(x => x.id === pid); return p ? `${p.codigo} ${p.descricao}` : pid }
  return (
    <>
      <div className="topo"><h1>Ficha técnica e variantes</h1></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <div className="filtros"><label>Produto<select value={id} onChange={e => carregar(e.target.value)} style={{ minWidth: 320 }}><option value="" />
        {produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} {p.descricao}</option>)}</select></label></div>
      {ficha && <>
        {ficha.variante_de && <div className="aviso">Este produto é variante de {nome(ficha.variante_de)} ({Object.entries(ficha.atributos_variante ?? {}).map(([k, v]) => `${k}: ${v}`).join(', ')}).</div>}
        <h2>Ficha técnica</h2>
        <table><thead><tr><th>Grupo</th><th>Característica</th><th>Valor</th><th>Unidade</th><th /></tr></thead>
          <tbody>{linhas.map((l, i) => { const set = (k: string, v: string) => setLinhas(linhas.map((x, j) => j === i ? { ...x, [k]: v } : x))
            return <tr key={i}><td><input value={l.grupo} onChange={e => set('grupo', e.target.value)} /></td><td><input value={l.nome} onChange={e => set('nome', e.target.value)} /></td>
              <td><input value={l.valor} onChange={e => set('valor', e.target.value)} /></td><td><input value={l.unidade} style={{ width: 80 }} onChange={e => set('unidade', e.target.value)} /></td>
              <td><button className="pequeno perigo" onClick={() => setLinhas(linhas.filter((_, j) => j !== i))}>×</button></td></tr> })}</tbody></table>
        <div className="botoes"><button onClick={() => setLinhas([...linhas, { grupo: '', nome: '', valor: '', unidade: '' }])}>+ Característica</button>
          <button className="primario" onClick={() => tentar(async () => { await api(`/cadastros/produtos/${id}/ficha-tecnica`, { method: 'PUT', body: linhas.map(l => ({ ...l, grupo: l.grupo || null, unidade: l.unidade || null })) }); setMsg('Ficha técnica salva') }, setErro, () => carregar(id))}>Salvar ficha</button></div>
        {!ficha.variante_de && <>
          <h2>Variantes</h2>
          <table><thead><tr><th>Produto (SKU)</th>{ficha.eixos.map((e: string) => <th key={e}>{e}</th>)}<th /></tr></thead>
            <tbody>{ficha.variantes.map((v: any) => <tr key={v.produto_id}><td>{v.codigo} {v.descricao}</td>{ficha.eixos.map((e: string) => <td key={e}>{v.atributos[e]}</td>)}
              <td><button className="pequeno perigo" onClick={() => tentar(() => api(`/cadastros/produtos/${id}/variantes/${v.produto_id}`, { method: 'DELETE' }), setErro, () => carregar(id))}>Remover</button></td></tr>)}</tbody></table>
          <div className="form">
            <label className="span2">Produto da variante<select value={variante.produto_id} onChange={e => setVariante({ ...variante, produto_id: e.target.value })}><option value="" />
              {produtos.filter(p => String(p.id) !== id).map(p => <option key={p.id} value={p.id}>{p.codigo} {p.descricao}</option>)}</select></label>
            <label className="span2">Atributos (ex.: cor=azul; tamanho=G)<input value={variante.atributos} placeholder={ficha.eixos.map((e: string) => `${e}=`).join('; ')} onChange={e => setVariante({ ...variante, atributos: e.target.value })} /></label>
            <div className="botoes span4"><button onClick={() => tentar(() => api(`/cadastros/produtos/${id}/variantes`, { body: {
              produto_id: Number(variante.produto_id),
              atributos: Object.fromEntries(variante.atributos.split(';').map(p => p.split('=').map(x => x.trim())).filter(p => p.length === 2 && p[0])) } }),
              setErro, () => { setVariante({ produto_id: '', atributos: '' }); carregar(id) })}>Incluir variante</button></div></div></>}
      </>}
    </>
  )
}
