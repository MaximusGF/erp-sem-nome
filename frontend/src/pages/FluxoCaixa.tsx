import { useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'

export default function FluxoCaixa() {
  const [periodo, setPeriodo] = useState({ inicio: hoje(), fim: hoje(30) })
  const [somenteComMovimento, setSomenteComMovimento] = useState(true)
  const [fluxo, setFluxo] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => {
    setErro('')
    api(`/financeiro/fluxo-caixa?inicio=${periodo.inicio}&fim=${periodo.fim}`).then(setFluxo).catch(e => setErro(e.message))
  }, [periodo])

  const dias = (fluxo?.dias ?? []).filter((d: any) => !somenteComMovimento || d.receber || d.pagar)

  return (
    <>
      <div className="topo"><h1>Fluxo de caixa projetado</h1></div>
      <div className="filtros">
        <label>Início<input type="date" value={periodo.inicio} onChange={e => setPeriodo({ ...periodo, inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={periodo.fim} onChange={e => setPeriodo({ ...periodo, fim: e.target.value })} /></label>
        <label style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <input type="checkbox" checked={somenteComMovimento} onChange={e => setSomenteComMovimento(e.target.checked)} />Somente dias com movimento
        </label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {fluxo && (
        <>
          <div className="cards">
            <div className="card kpi"><div className="rotulo">Saldo atual em bancos</div><div className="valor">{brl(fluxo.saldo_atual)}</div></div>
            <div className={`card kpi${fluxo.atrasado_receber ? ' alerta' : ''}`}><div className="rotulo">A receber em atraso (fora da projeção)</div><div className="valor">{brl(fluxo.atrasado_receber)}</div></div>
            <div className={`card kpi${fluxo.atrasado_pagar ? ' alerta' : ''}`}><div className="rotulo">A pagar em atraso (fora da projeção)</div><div className="valor">{brl(fluxo.atrasado_pagar)}</div></div>
            <div className="card kpi"><div className="rotulo">Saldo projetado no fim</div><div className="valor">{brl(fluxo.dias.at(-1)?.saldo)}</div></div>
          </div>
          {fluxo.posicao_bancaria_conciliada?.length > 0 && <div className="card" style={{ marginBottom: 16 }}>
            <strong>Posição informada pelo banco (extrato)</strong> <span className="muted">— a projeção abaixo não substitui a posição conciliada</span>
            <table><thead><tr><th>Conta</th><th className="num">Saldo do banco</th><th>Data do extrato</th><th>Conciliação</th></tr></thead>
              <tbody>{fluxo.posicao_bancaria_conciliada.map((c: any) => <tr key={c.conta_id}><td>#{c.conta_id}</td><td className="num">{c.saldo_banco != null ? brl(c.saldo_banco) : '—'}</td>
                <td>{c.data_extrato ? dataBR(c.data_extrato) : 'sem extrato'}</td><td>{c.conciliada ? 'conciliada' : `${c.linhas_pendentes} linha(s) pendente(s)`}</td></tr>)}</tbody></table>
          </div>}
          <div className="tabela">
            <table>
              <thead><tr><th>Data</th><th className="num">Entradas previstas</th><th className="num">Saídas previstas</th><th className="num">Saldo projetado</th></tr></thead>
              <tbody>
                {dias.map((d: any) => (
                  <tr key={d.data}>
                    <td>{dataBR(d.data)}</td>
                    <td className="num credito">{d.receber ? brl(d.receber) : ''}</td>
                    <td className="num debito">{d.pagar ? brl(d.pagar) : ''}</td>
                    <td className={`num${d.saldo < 0 ? ' vencido' : ''}`}>{brl(d.saldo)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {dias.length === 0 && <div className="vazio">Nenhum título previsto no período.</div>}
          </div>
        </>
      )}
    </>
  )
}
