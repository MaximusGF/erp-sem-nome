import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

/** Conciliação lado a lado: extrato do banco (OFX) × movimentos do ERP (ERP-0110, ERP-0128). */
export default function ConciliacaoBancaria() {
  const [contas, setContas] = useState<any[]>([])
  const [conta, setConta] = useState<number | null>(null)
  const [de, setDe] = useState(hoje(-30))
  const [ate, setAte] = useState(hoje())
  const [d, setD] = useState<any | null>(null)
  const [linha, setLinha] = useState<number | null>(null)
  const [marcados, setMarcados] = useState<number[]>([])
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')

  useEffect(() => { api<any[]>('/financeiro/contas').then(cs => setContas(cs.filter(c => c.tipo !== 'CAIXA'))).catch(e => setErro(e.message)) }, [])
  const atual = conta ?? contas[0]?.id ?? null
  const carregar = useCallback(() => {
    if (!atual) return
    api(`/bancario/conciliacao?conta_id=${atual}&de=${de}&ate=${ate}`).then(setD).catch(e => setErro(e.message))
  }, [atual, de, ate])
  useEffect(carregar, [carregar])

  const tentar = async (acao: () => Promise<unknown>, ok?: string) => {
    try { setErro(''); await acao(); if (ok) setMsg(ok); setLinha(null); setMarcados([]); carregar() } catch (e: any) { setErro(e.message) }
  }
  const importar = (arquivo: File) => {
    const form = new FormData(); form.append('conta_id', String(atual)); form.append('arquivo', arquivo)
    tentar(async () => {
      const r = await api<any>('/bancario/extratos/ofx', { form })
      setMsg(`Extrato importado: ${r.transacoes} transação(ões)${r.duplicadas ? `, ${r.duplicadas} já existentes ignoradas` : ''}.`)
    })
  }
  const selecionada = d?.banco.find((l: any) => l.id === linha)
  const somaMarcada = (d?.erp ?? []).filter((m: any) => marcados.includes(m.id)).reduce((s: number, m: any) => s + Number(m.valor), 0)
  const alternar = (id: number) => setMarcados(m => m.includes(id) ? m.filter(x => x !== id) : [...m, id])

  return (
    <>
      <div className="topo">
        <h1>Conciliação bancária</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <label className="botao">Importar extrato OFX<input type="file" accept=".ofx,.OFX" hidden onChange={e => e.target.files?.[0] && importar(e.target.files[0])} /></label>
          <button className="primario" onClick={() => tentar(async () => {
            const r = await api<any>('/bancario/conciliacao/sugeridos', { body: { conta_id: atual, de, ate } })
            setMsg(`${r.conciliadas} sugestão(ões) confirmada(s).`)
          })}>Aceitar sugestões</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <div className="filtros">
        <label className="campo">Conta<select value={atual ?? ''} onChange={e => setConta(Number(e.target.value))}>
          {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label className="campo">De<input type="date" value={de} onChange={e => setDe(e.target.value)} /></label>
        <label className="campo">Até<input type="date" value={ate} onChange={e => setAte(e.target.value)} /></label>
      </div>
      {d && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Pendentes no banco</div><div className="valor">{d.pendentes_banco}</div></div>
          <div className="card kpi"><div className="rotulo">Pendentes no ERP</div><div className="valor">{d.pendentes_erp}</div></div>
          <div className="card kpi"><div className="rotulo">Saldo no ERP</div><div className="valor">{brl(d.saldo_erp)}</div></div>
          <div className={`card kpi${d.diferenca_saldo ? ' alerta' : ''}`}><div className="rotulo">Saldo do banco {d.data_saldo_banco ? `em ${dataBR(d.data_saldo_banco)}` : ''}</div>
            <div className="valor">{d.saldo_banco === null ? '—' : brl(d.saldo_banco)}</div>
            {d.diferenca_saldo !== null && <div className="muted" style={{ fontSize: 12 }}>diferença {brl(d.diferenca_saldo)}</div>}</div>
        </div>
      )}
      <p className="muted">Escolha uma linha do banco à esquerda e marque à direita o movimento (ou os movimentos, se o banco
        agrupou) que somam o mesmo valor. Linhas em amarelo têm sugestão. Tarifa ou rendimento que só existe no banco: "Lançar".
        Desconciliar desfaz só o vínculo.</p>
      {selecionada && (
        <div className="aviso">
          Linha {dataBR(selecionada.data)} · {selecionada.descricao} · <strong>{brl(selecionada.valor)}</strong> — marcado no ERP:
          <strong> {brl(somaMarcada)}</strong>
          <span style={{ marginLeft: 12 }}>
            <button className="primario pequeno" disabled={!marcados.length || Math.abs(somaMarcada - Number(selecionada.valor)) > 0.004}
              onClick={() => tentar(() => api(`/bancario/conciliacao/linhas/${selecionada.id}/conciliar`, { body: { movimento_ids: marcados } }), 'Linha conciliada.')}>Conciliar</button>
            <button className="pequeno" onClick={() => tentar(() => api(`/bancario/conciliacao/linhas/${selecionada.id}/lancar`, { body: {} }), 'Lançado no ERP e conciliado.')}>Lançar no ERP</button>
            <button className="pequeno" onClick={async () => { const motivo = await pedirTexto('Motivo para ignorar'); if (motivo) tentar(() => api(`/bancario/conciliacao/linhas/${selecionada.id}/ignorar`, { body: { motivo } })) }}>Ignorar</button>
          </span>
        </div>
      )}
      {d && (
        <div className="lado-a-lado">
          <div>
            <h2>Banco</h2>
            <div className="tabela"><table>
              <thead><tr><th>Data</th><th>Descrição</th><th className="num">Valor</th><th>Situação</th><th></th></tr></thead>
              <tbody>{d.banco.map((l: any) => (
                <tr key={l.id} className={l.id === linha ? 'selecionado' : l.sugestao_movimento_id ? 'sugerido' : ''}
                  onClick={() => { if (l.estado === 'PENDENTE') { setLinha(l.id); setMarcados(l.sugestao_movimento_id ? [l.sugestao_movimento_id] : []) } }}>
                  <td>{dataBR(l.data)}</td><td>{l.descricao}{l.documento && <div className="muted">doc {l.documento}</div>}</td>
                  <td className="num">{brl(l.valor)}</td>
                  <td><span className={`status ${l.estado === 'CONCILIADA' ? 'BAIXADO' : l.estado === 'IGNORADA' ? '' : 'ABERTO'}`}>{rotuloCodigo(l.estado)}</span></td>
                  <td className="acoes">{l.estado === 'CONCILIADA' && <button className="pequeno" onClick={async ev => {
                    ev.stopPropagation(); const motivo = await pedirTexto('Motivo'); if (motivo) tentar(() => api(`/bancario/conciliacao/linhas/${l.id}/desconciliar`, { body: { motivo } }), 'Desconciliada.')
                  }}>Desconciliar</button>}</td>
                </tr>
              ))}</tbody>
            </table>{d.banco.length === 0 && <div className="vazio">Importe o extrato OFX da conta.</div>}</div>
          </div>
          <div>
            <h2>ERP</h2>
            <div className="tabela"><table>
              <thead><tr><th></th><th>Data</th><th>Histórico</th><th className="num">Valor</th><th>Origem</th></tr></thead>
              <tbody>{d.erp.map((m: any) => (
                <tr key={m.id} className={marcados.includes(m.id) ? 'selecionado' : ''}>
                  <td>{!m.conciliado && <input type="checkbox" disabled={!linha} checked={marcados.includes(m.id)} onChange={() => alternar(m.id)} />}</td>
                  <td>{dataBR(m.data)}</td><td>{m.historico}{m.documento && <div className="muted">doc {m.documento}</div>}</td>
                  <td className="num">{brl(m.valor)}</td><td>{m.conciliado ? <span className="status BAIXADO">conciliado</span> : m.origem}</td>
                </tr>
              ))}</tbody>
            </table></div>
          </div>
        </div>
      )}
    </>
  )
}
