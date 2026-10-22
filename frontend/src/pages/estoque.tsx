import { useEffect, useState } from 'react'
import { api, brl, dataBR, num } from '../api'

export function Saldos() {
  const [linhas, setLinhas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ q: '', abaixo_minimo: false, somente_com_saldo: true })
  useEffect(() => {
    const qs = new URLSearchParams({ q: filtro.q, abaixo_minimo: String(filtro.abaixo_minimo),
      somente_com_saldo: String(filtro.somente_com_saldo) })
    api(`/estoque/saldos?${qs}`).then(setLinhas)
  }, [filtro])
  const total = linhas.reduce((s, l) => s + l.valor, 0)
  return (
    <>
      <div className="topo"><h1>Saldos de estoque</h1></div>
      <div className="filtros">
        <input placeholder="Produto…" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} />
        <label className="inline"><input type="checkbox" checked={filtro.somente_com_saldo}
          onChange={e => setFiltro({ ...filtro, somente_com_saldo: e.target.checked })} />Somente com saldo</label>
        <label className="inline"><input type="checkbox" checked={filtro.abaixo_minimo}
          onChange={e => setFiltro({ ...filtro, abaixo_minimo: e.target.checked })} />Abaixo do mínimo</label>
      </div>
      <div className="tabela"><table>
        <thead><tr><th>Produto</th><th>Local</th><th className="num">Quantidade</th><th className="num">Mínimo</th>
          <th className="num">Custo médio</th><th className="num">Valor</th></tr></thead>
        <tbody>{linhas.map(l => (
          <tr key={`${l.produto_id}-${l.local_id}`}>
            <td>{l.produto_codigo} - {l.produto_descricao}</td><td>{l.local_descricao}</td>
            <td className={`num${l.abaixo_minimo ? ' vencido' : ''}`}>{num(l.quantidade, 2)} {l.unidade}</td>
            <td className="num">{num(l.estoque_minimo, 2)}</td><td className="num">{num(l.custo_medio, 4)}</td>
            <td className="num">{brl(l.valor)}</td>
          </tr>
        ))}</tbody>
        {linhas.length > 0 && <tfoot><tr><td colSpan={5}><strong>Valor total do estoque</strong></td><td className="num"><strong>{brl(total)}</strong></td></tr></tfoot>}
      </table>{linhas.length === 0 && <div className="vazio">Nenhum saldo.</div>}</div>
    </>
  )
}

export function Kardex() {
  const [produtos, setProdutos] = useState<any[]>([])
  const [locais, setLocais] = useState<any[]>([])
  const [sel, setSel] = useState({ produto_id: '', local_id: '' })
  const [linhas, setLinhas] = useState<any[]>([])
  useEffect(() => {
    api('/cadastros/produtos').then(setProdutos)
    api('/estoque/locais').then(l => { setLocais(l); if (l[0]) setSel(s => ({ ...s, local_id: String(l[0].id) })) })
  }, [])
  useEffect(() => {
    if (sel.produto_id && sel.local_id) api(`/estoque/kardex?produto_id=${sel.produto_id}&local_id=${sel.local_id}`).then(setLinhas)
  }, [sel])
  return (
    <>
      <div className="topo"><h1>Kardex (ficha de estoque)</h1></div>
      <div className="filtros">
        <label>Produto<select value={sel.produto_id} onChange={e => setSel({ ...sel, produto_id: e.target.value })}>
          <option value="" />{produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} - {p.descricao}</option>)}</select></label>
        <label>Local<select value={sel.local_id} onChange={e => setSel({ ...sel, local_id: e.target.value })}>
          {locais.map(l => <option key={l.id} value={l.id}>{l.codigo} - {l.descricao}</option>)}</select></label>
      </div>
      <div className="tabela"><table>
        <thead><tr><th>Data</th><th>Histórico</th><th className="num">Entrada</th><th className="num">Saída</th>
          <th className="num">Custo unit.</th><th className="num">Saldo</th><th className="num">Custo médio</th></tr></thead>
        <tbody>{linhas.map(k => (
          <tr key={k.id} style={k.estorno ? { opacity: 0.6 } : undefined}>
            <td>{dataBR(k.data)}</td><td>{k.historico}{k.estorno ? ' (estornado)' : ''}</td>
            <td className="num credito">{k.tipo === 'E' ? num(k.quantidade, 2) : ''}</td>
            <td className="num debito">{k.tipo === 'S' ? num(k.quantidade, 2) : ''}</td>
            <td className="num">{num(k.custo_unitario, 4)}</td><td className="num">{num(k.saldo_quantidade, 2)}</td>
            <td className="num">{num(k.custo_medio, 4)}</td>
          </tr>
        ))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Selecione um produto.</div>}</div>
    </>
  )
}
