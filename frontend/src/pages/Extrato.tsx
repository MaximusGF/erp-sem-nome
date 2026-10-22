import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'

export default function Extrato() {
  const [contas, setContas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ conta_id: '', de: hoje(-30), ate: hoje() })
  const [movs, setMovs] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [transf, setTransf] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => { api('/financeiro/contas').then(setContas) }, [])

  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (filtro.conta_id) qs.set('conta_id', filtro.conta_id)
    if (filtro.de) qs.set('de', filtro.de)
    if (filtro.ate) qs.set('ate', filtro.ate)
    api(`/financeiro/movimentos?${qs}`).then(setMovs).catch(e => setErro(e.message))
  }, [filtro])
  useEffect(() => { carregar() }, [carregar])

  const nomeConta = (id: number) => contas.find(c => c.id === id)?.descricao ?? id
  const creditos = movs.filter(m => m.tipo === 'CREDITO').reduce((s, m) => s + m.valor, 0)
  const debitos = movs.filter(m => m.tipo === 'DEBITO').reduce((s, m) => s + m.valor, 0)

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api('/financeiro/movimentos', { body: { ...novo, conta_bancaria_id: Number(novo.conta_bancaria_id), valor: Number(novo.valor) } })
      setNovo(null)
      carregar()
      api('/financeiro/contas').then(setContas)
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo">
        <h1>Movimentação bancária</h1>
        <button onClick={() => { setErro(''); setTransf({ conta_origem_id: contas[0]?.id ?? '', conta_destino_id: contas[1]?.id ?? '', data: hoje(), valor: '' }) }}>
          Transferência entre contas
        </button>
        <button className="primario" onClick={() => { setErro(''); setNovo({ conta_bancaria_id: filtro.conta_id || contas[0]?.id || '', data: hoje(), tipo: 'DEBITO', valor: '', historico: '' }) }}>
          Lançamento manual
        </button>
      </div>
      <div className="filtros">
        <label>Conta
          <select value={filtro.conta_id} onChange={e => setFiltro({ ...filtro, conta_id: e.target.value })}>
            <option value="">Todas</option>{contas.map(c => <option key={c.id} value={c.id}>{c.descricao} ({brl(c.saldo)})</option>)}
          </select>
        </label>
        <label>De<input type="date" value={filtro.de} onChange={e => setFiltro({ ...filtro, de: e.target.value })} /></label>
        <label>Até<input type="date" value={filtro.ate} onChange={e => setFiltro({ ...filtro, ate: e.target.value })} /></label>
      </div>
      {erro && !novo && !transf && <div className="erro">{erro}</div>}
      <div className="tabela">
        <table>
          <thead><tr><th>Data</th><th>Conta</th><th>Histórico</th><th>Origem</th><th className="num">Crédito</th><th className="num">Débito</th></tr></thead>
          <tbody>
            {movs.map(m => (
              <tr key={m.id}>
                <td>{dataBR(m.data)}</td><td>{nomeConta(m.conta_bancaria_id)}</td><td>{m.historico}</td><td>{m.origem}</td>
                <td className="num credito">{m.tipo === 'CREDITO' ? brl(m.valor) : ''}</td>
                <td className="num debito">{m.tipo === 'DEBITO' ? brl(m.valor) : ''}</td>
              </tr>
            ))}
          </tbody>
          {movs.length > 0 && (
            <tfoot><tr><td colSpan={4}><strong>Totais do período</strong></td><td className="num credito"><strong>{brl(creditos)}</strong></td><td className="num debito"><strong>{brl(debitos)}</strong></td></tr></tfoot>
          )}
        </table>
        {movs.length === 0 && <div className="vazio">Nenhum movimento no período.</div>}
      </div>

      {transf && (
        <Modal estreito titulo="Transferência entre contas" onFechar={() => setTransf(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={async e => {
            e.preventDefault()
            try {
              await api('/financeiro/transferencias', { body: { ...transf, conta_origem_id: Number(transf.conta_origem_id),
                conta_destino_id: Number(transf.conta_destino_id), valor: Number(transf.valor) } })
              setTransf(null); carregar(); api('/financeiro/contas').then(setContas)
            } catch (e: any) { setErro(e.message) }
          }}>
            <div className="form">
              <label className="span4">De<select required value={transf.conta_origem_id} onChange={e => setTransf({ ...transf, conta_origem_id: e.target.value })}>
                {contas.filter(c => c.ativa).map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
              <label className="span4">Para<select required value={transf.conta_destino_id} onChange={e => setTransf({ ...transf, conta_destino_id: e.target.value })}>
                {contas.filter(c => c.ativa).map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
              <label className="span2">Data<input type="date" required value={transf.data} onChange={e => setTransf({ ...transf, data: e.target.value })} /></label>
              <label className="span2">Valor<input type="number" step="0.01" min="0.01" required value={transf.valor} onChange={e => setTransf({ ...transf, valor: e.target.value })} /></label>
            </div>
            <div className="botoes"><button type="button" onClick={() => setTransf(null)}>Cancelar</button><button className="primario">Transferir</button></div>
          </form>
        </Modal>
      )}

      {novo && (
        <Modal estreito titulo="Lançamento manual" onFechar={() => setNovo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <div className="form">
              <label className="span4">Conta *
                <select required value={novo.conta_bancaria_id} onChange={e => setNovo({ ...novo, conta_bancaria_id: e.target.value })}>
                  <option value="" />{contas.filter(c => c.ativa).map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}
                </select>
              </label>
              <label className="span2">Tipo
                <select value={novo.tipo} onChange={e => setNovo({ ...novo, tipo: e.target.value })}>
                  <option value="CREDITO">Crédito (entrada)</option><option value="DEBITO">Débito (saída)</option>
                </select>
              </label>
              <label className="span2">Data<input type="date" required value={novo.data} onChange={e => setNovo({ ...novo, data: e.target.value })} /></label>
              <label className="span4">Valor *<input type="number" step="0.01" min="0.01" required value={novo.valor} onChange={e => setNovo({ ...novo, valor: e.target.value })} /></label>
              <label className="span4">Histórico *<input required value={novo.historico} onChange={e => setNovo({ ...novo, historico: e.target.value })} /></label>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setNovo(null)}>Cancelar</button>
              <button type="submit" className="primario">Lançar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
