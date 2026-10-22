import { useEffect, useState } from 'react'
import { api, baixar, brl, hoje, num } from '../api'

type Meta = {
  chave: string; nome: string; descricao: string; tem_periodo: boolean
  dimensoes: { chave: string; rotulo: string }[]
  medidas: { chave: string; rotulo: string; formato: string }[]
  padrao: { linhas?: string[]; medidas?: string[] }
}

export default function Cubos() {
  const [cubos, setCubos] = useState<{ chave: string; nome: string; descricao: string }[]>([])
  const [chave, setChave] = useState('')
  const [meta, setMeta] = useState<Meta | null>(null)
  const [linhas, setLinhas] = useState<string[]>([])
  const [medidas, setMedidas] = useState<string[]>([])
  const [periodo, setPeriodo] = useState({ de: hoje(-90), ate: hoje() })
  const [res, setRes] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => { api('/cubos').then(c => { setCubos(c); if (c[0]) setChave(c[0].chave) }).catch(e => setErro(e.message)) }, [])
  useEffect(() => {
    if (!chave) return
    setRes(null)
    api<Meta>(`/cubos/${chave}`).then(m => {
      setMeta(m)
      setLinhas(m.padrao.linhas ?? (m.dimensoes[0] ? [m.dimensoes[0].chave] : []))
      setMedidas(m.padrao.medidas ?? (m.medidas[0] ? [m.medidas[0].chave] : []))
    }).catch(e => setErro(e.message))
  }, [chave])

  const toggle = (lista: string[], set: (v: string[]) => void, v: string) =>
    set(lista.includes(v) ? lista.filter(x => x !== v) : [...lista, v])

  const corpo = () => ({ linhas, colunas: [], medidas, filtros: [],
    data_de: meta?.tem_periodo ? periodo.de : null, data_ate: meta?.tem_periodo ? periodo.ate : null })

  const executar = async () => {
    setErro('')
    try { setRes(await api(`/cubos/${chave}/executar`, { body: corpo() })) } catch (e: any) { setErro(e.message) }
  }

  const exportar = async (formato: string) => {
    if (!res || !meta) return
    const cols = [...linhas.map(d => ({ chave: d, rotulo: res.rotulos[d], tipo: 'texto' })),
                  ...medidas.map(m => ({ chave: m, rotulo: res.rotulos[m], tipo: meta.medidas.find(x => x.chave === m)?.formato === 'moeda' ? 'moeda' : 'numero' }))]
    await baixar('/relatorios/exportar', { method: 'POST', body: {
      titulo: meta.nome, subtitulo: meta.tem_periodo ? `${periodo.de} a ${periodo.ate}` : null, formato,
      colunas: cols, linhas: res.registros } })
  }

  const fmt = (m: string, v: any) => (meta?.medidas.find(x => x.chave === m)?.formato === 'moeda' ? brl(v) : num(v, 0))

  return (
    <>
      <div className="topo"><h1>Cubos de análise</h1>
        {res && <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => exportar('xlsx')}>Excel</button>
          <button onClick={() => exportar('pdf')}>PDF</button>
          <button onClick={() => exportar('csv')}>CSV</button>
        </div>}
      </div>
      <div className="filtros">
        <label>Cubo<select value={chave} onChange={e => setChave(e.target.value)} style={{ minWidth: 260 }}>
          {cubos.map(c => <option key={c.chave} value={c.chave}>{c.nome}</option>)}</select></label>
        {meta?.tem_periodo && <>
          <label>De<input type="date" value={periodo.de} onChange={e => setPeriodo({ ...periodo, de: e.target.value })} /></label>
          <label>Até<input type="date" value={periodo.ate} onChange={e => setPeriodo({ ...periodo, ate: e.target.value })} /></label>
        </>}
        <button className="primario" onClick={executar}>Montar</button>
      </div>
      {meta && <p className="muted">{meta.descricao}</p>}
      {erro && <div className="erro">{erro}</div>}
      {meta && (
        <div className="duas-colunas" style={{ marginBottom: 12 }}>
          <div className="card"><strong>Agrupar por (linhas)</strong>
            <div className="chips">{meta.dimensoes.map(d => (
              <button key={d.chave} className={`chip${linhas.includes(d.chave) ? ' on' : ''}`}
                onClick={() => toggle(linhas, setLinhas, d.chave)}>{d.rotulo}</button>))}</div>
          </div>
          <div className="card"><strong>Medidas</strong>
            <div className="chips">{meta.medidas.map(m => (
              <button key={m.chave} className={`chip${medidas.includes(m.chave) ? ' on' : ''}`}
                onClick={() => toggle(medidas, setMedidas, m.chave)}>{m.rotulo}</button>))}</div>
          </div>
        </div>
      )}
      {res && meta && (
        <div className="tabela"><table>
          <thead><tr>{linhas.map(d => <th key={d}>{res.rotulos[d]}</th>)}{medidas.map(m => <th key={m} className="num">{res.rotulos[m]}</th>)}</tr></thead>
          <tbody>{res.registros.map((r: any, i: number) => (
            <tr key={i}>{linhas.map(d => <td key={d}>{r[d] ?? '—'}</td>)}{medidas.map(m => <td key={m} className="num">{fmt(m, r[m])}</td>)}</tr>
          ))}</tbody>
        </table>{res.registros.length === 0 && <div className="vazio">Sem dados no período.</div>}
        {res.truncado && <div className="muted" style={{ padding: 8 }}>Resultado truncado; refine os filtros.</div>}</div>
      )}
    </>
  )
}
