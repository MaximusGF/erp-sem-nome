// claude-2 — V10 pacote A: confirmação por linha, remessas e ETA, propostas de data e recebimento provisório
import { useEffect, useState } from 'react'
import { api, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import { pedirTexto } from '../components/Dialogo'
import { Sel, Situacao, tentar, useLista } from './estoque_wms'

const FONTES = ['FORNECEDOR', 'TRANSPORTADORA', 'ARMADOR', 'COMPRADOR', 'ESTIMADA']

export function RemessasOc() {
  const { pode } = useAuth()
  const [ocs, setOcs] = useState<any[]>([])
  const [ocId, setOcId] = useState('')
  const [linhas, setLinhas] = useState<any[]>([])
  const [props, setProps] = useState<any[]>([])
  const [sla, setSla] = useState<number | ''>('')
  const [erro, setErro] = useState('')
  const [conf, setConf] = useState<Record<number, any>>({})
  const [rem, setRem] = useState<Record<number, any>>({})
  const carregar = (id = ocId) => {
    if (!id) return
    api(`/compras/ordens/${id}/linhas`).then(setLinhas).catch(e => setErro(e.message))
    api(`/compras/ordens/${id}/propostas-data`).then(setProps).catch(() => setProps([]))
  }
  useEffect(() => {
    api('/compras/ordens').then((l: any[]) => setOcs(l.filter(o => ['EMITIDA', 'CONFIRMADA', 'PARCIAL'].includes(o.status)))).catch(() => undefined)
    api('/compras/parametros-confirmacao').then(p => setSla(p.horas_sla_confirmacao)).catch(() => undefined)
  }, [])
  useEffect(() => { setConf({}); setRem({}); carregar() }, [ocId]) // eslint-disable-line react-hooks/exhaustive-deps
  const confirmar = (item_id: number) => { const c = conf[item_id]; tentar(() => api(`/compras/ordens/${ocId}/confirmacao-linhas`, { body: { linhas: [{ item_id, quantidade: Number(c.quantidade), data: c.data, fonte: c.fonte || 'FORNECEDOR' }] } }), setErro, setLinhas) }
  const remeter = (item_id: number) => { const r = rem[item_id]; tentar(() => api(`/compras/ordens/${ocId}/remessas`, { body: { item_id, quantidade: Number(r.quantidade), eta: r.eta, fonte: r.fonte || null } }), setErro, l => { setLinhas(l); setRem({ ...rem, [item_id]: undefined }) }) }
  const decidir = async (p: any, aceitar: boolean) => { const parecer = aceitar ? null : await pedirTexto('Motivo da recusa:'); if (aceitar || parecer) tentar(() => api(`/compras/ordens/${ocId}/propostas-data/${p.id}/decidir`, { body: { aceitar, parecer } }), setErro, () => carregar()) }
  return (
    <>
      <div className="topo"><h1>Remessas e previsão de entrega (ETA)</h1></div>
      <p className="muted">Confirmação por linha da OC e remessas parciais. A data só vira previsão firme quando a fonte é o fornecedor, a transportadora, o armador ou o comprador; "estimada" não move a previsão nem avisa Estoque e Comercial.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label>OC<Sel itens={ocs} value={ocId} rotulo={o => `${o.numero} - ${o.fornecedor}`} onChange={setOcId} /></label>
        {sla !== '' && <label>Prazo para o fornecedor confirmar (horas)<input type="number" min={1} value={sla} disabled={!pode('CMP_ORDENS', 'confirmar')} onChange={e => setSla(Number(e.target.value))}
          onBlur={() => tentar(() => api('/compras/parametros-confirmacao', { method: 'PUT', body: { horas_sla_confirmacao: Number(sla) } }), setErro)} /></label>}
      </div>
      {linhas.map(l => <div key={l.item_id} className="card">
        <h3>{l.item} · {l.descricao}</h3>
        <p className="muted">Pedida {num(l.quantidade, 2)} · confirmada {l.confirmada === null ? '—' : `${num(l.confirmada, 2)} em ${dataBR(l.data_confirmada)} (${l.fonte_confirmacao})`} · em remessas {num(l.em_remessas, 2)}</p>
        {l.remessas.length > 0 && <div className="tabela"><table><thead><tr><th>Qtd</th><th>ETA</th><th>Fonte</th><th>Origem</th></tr></thead>
          <tbody>{l.remessas.map((r: any) => <tr key={r.id}><td className="num">{num(r.quantidade, 2)}</td><td>{dataBR(r.eta)}</td><td>{r.fonte} {r.firme ? '' : '(estimado)'}</td><td>{r.origem}</td></tr>)}</tbody></table></div>}
        {pode('CMP_ORDENS', 'consultar') && <div className="form">
          <label>Qtd confirmada<input type="number" step="any" value={conf[l.item_id]?.quantidade ?? ''} onChange={e => setConf({ ...conf, [l.item_id]: { ...conf[l.item_id], quantidade: e.target.value } })} /></label>
          <label>Data<input type="date" value={conf[l.item_id]?.data ?? ''} onChange={e => setConf({ ...conf, [l.item_id]: { ...conf[l.item_id], data: e.target.value } })} /></label>
          <label>Fonte<select value={conf[l.item_id]?.fonte ?? 'FORNECEDOR'} onChange={e => setConf({ ...conf, [l.item_id]: { ...conf[l.item_id], fonte: e.target.value } })}>{FONTES.map(f => <option key={f}>{f}</option>)}</select></label>
          <div className="botoes"><button disabled={!conf[l.item_id]?.quantidade || !conf[l.item_id]?.data} onClick={() => confirmar(l.item_id)}>Confirmar linha</button></div>
          <label>Qtd da remessa<input type="number" step="any" value={rem[l.item_id]?.quantidade ?? ''} onChange={e => setRem({ ...rem, [l.item_id]: { ...rem[l.item_id], quantidade: e.target.value } })} /></label>
          <label>ETA<input type="date" min={hoje()} value={rem[l.item_id]?.eta ?? ''} onChange={e => setRem({ ...rem, [l.item_id]: { ...rem[l.item_id], eta: e.target.value } })} /></label>
          <label>Fonte do ETA<select value={rem[l.item_id]?.fonte ?? ''} onChange={e => setRem({ ...rem, [l.item_id]: { ...rem[l.item_id], fonte: e.target.value } })}><option value="">Estimada</option>{FONTES.slice(0, 4).map(f => <option key={f}>{f}</option>)}</select></label>
          <div className="botoes"><button className="primario" disabled={!rem[l.item_id]?.quantidade || !rem[l.item_id]?.eta} onClick={() => remeter(l.item_id)}>Registrar remessa</button></div>
        </div>}
      </div>)}
      {ocId && props.length > 0 && <>
        <h2>Datas propostas pelo fornecedor</h2>
        <div className="tabela"><table><thead><tr><th>Data proposta</th><th>Motivo</th><th>Origem</th><th>Situação</th><th /></tr></thead>
          <tbody>{props.map(p => <tr key={p.id}><td>{dataBR(p.data_proposta)}</td><td>{p.motivo}</td><td>{p.origem ?? p.proposta_por}</td><td><Situacao s={p.status} /></td>
            <td>{p.status === 'PENDENTE' && pode('CMP_ORDENS', 'confirmar') && <><button className="pequeno" onClick={() => decidir(p, true)}>Aceitar</button><button className="pequeno perigo" onClick={() => decidir(p, false)}>Recusar</button></>}</td></tr>)}</tbody></table></div>
      </>}
    </>
  )
}

export function RecebimentosProvisorios() {
  const { pode } = useAuth()
  const { lista, carregar, erro, setErro } = useLista('/compras/recebimentos-provisorios')
  const [recs, setRecs] = useState<any[]>([])
  const [recId, setRecId] = useState('')
  const [nota, setNota] = useState<Record<number, string>>({})
  useEffect(() => { api('/compras/recebimentos?status=EM_CONFERENCIA').then(setRecs).catch(() => undefined) }, [lista])
  const marcar = async () => { const motivo = await pedirTexto('Por que a nota ainda não chegou?'); if (motivo) tentar(() => api(`/compras/recebimentos/${recId}/provisorio`, { body: { motivo } }), setErro, () => { setRecId(''); carregar() }) }
  return (
    <>
      <div className="topo"><h1>Recebimentos provisórios (sem nota)</h1></div>
      <p className="muted">A carga chegou antes da nota. Enquanto a nota fiscal não for informada, o aceite fica bloqueado: nada entra no estoque nem no financeiro.</p>
      {erro && <div className="erro">{erro}</div>}
      {pode('CMP_RECEBIMENTOS', 'incluir') && <div className="filtros">
        <label>Recebimento em conferência<Sel itens={recs.filter(r => !lista.some(p => p.id === r.id))} value={recId} rotulo={r => `${r.numero} · OC ${r.oc ?? r.ordem_id}`} onChange={setRecId} /></label>
        <button disabled={!recId} onClick={marcar}>Marcar como provisório</button></div>}
      <div className="tabela"><table><thead><tr><th>Recebimento</th><th>OC</th><th>Motivo</th><th>Nota fiscal</th><th /></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id}><td>{r.numero}</td><td>{r.ordem_id}</td><td>{r.motivo}</td>
          <td><input value={nota[r.id] ?? ''} placeholder="Nº da nota" onChange={e => setNota({ ...nota, [r.id]: e.target.value })} /></td>
          <td>{pode('CMP_RECEBIMENTOS', 'incluir') && <button className="pequeno primario" disabled={!nota[r.id]} onClick={() => tentar(() => api(`/compras/recebimentos/${r.id}/nota`, { body: { nota_fiscal: nota[r.id] } }), setErro, carregar)}>Informar nota</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum recebimento aguardando nota.</div>}</div>
    </>
  )
}
