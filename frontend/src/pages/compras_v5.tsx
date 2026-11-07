import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Compras — v5 domínio 04: não conformidade de fornecimento (decisão sobre a mercadoria e correção, contestação
 *  do fornecedor) e versões da OC confirmada (revisão só para menos). */
const DECISOES = ['DEVOLVER', 'SUBSTITUIR', 'ACEITAR_COM_ABATIMENTO', 'SUCATEAR', 'ACEITAR']

export function NcFornecimento() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [ocs, setOcs] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [nova, setNova] = useState<any | null>(null)
  const [acao, setAcao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/nc-fornecimento').then(l => { setLista(l); setSel((s: any) => s && l.find(x => x.id === s.id)) }).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar(); api<any>('/compras/ordens?abertas=true').then(r => setOcs(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setOcs([])) }, [carregar])
  const exec = async (fn: () => Promise<any>) => { try { setErro(''); const r = await fn(); carregar(); if (r?.id) setSel(r); return true } catch (e: any) { setErro(e.message); return false } }
  return <>
    <div className="topo"><h1>Não conformidade de fornecimento</h1>{pode('CMP_RECEBIMENTOS', 'incluir') && <button className="primario" onClick={() => setNova({ ordem_id: '', oc_item_id: '', tipo: 'AVARIA', descricao: '', quantidade: 0 })}>Abrir NC</button>}</div>
    <p className="muted">A disputa só encerra com decisão sobre a mercadoria e correção do fornecedor verificada; o fornecedor contesta e informa a correção pelo portal, e a contestação é respondida antes de encerrar.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="cards">{['ABERTA', 'CONTESTADA', 'AGUARDANDO_CORRECAO', 'CORRECAO_INFORMADA'].map(e => <Kpi key={e} rotulo={rotuloCodigo(e)} valor={lista.filter(x => x.estado === e).length} />)}</div>
    <table><thead><tr><th>#</th><th>Fornecedor</th><th>OC</th><th>Tipo</th><th>Descrição</th><th>Decisão</th><th>Prazo correção</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(n => <tr key={n.id} className={sel?.id === n.id ? 'selecionada' : ''} style={{ cursor: 'pointer' }} onClick={() => setSel(n)}>
        <td>{n.id}</td><td>{n.fornecedor}</td><td>{n.ordem_id}</td><td>{rotuloCodigo(n.tipo)}</td><td>{n.descricao}</td><td>{n.decisao_mercadoria ? rotuloCodigo(n.decisao_mercadoria) : '—'}</td>
        <td>{n.prazo_correcao ? dataBR(n.prazo_correcao) : '—'}</td><td><Situacao s={n.estado} /></td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nenhuma NC de fornecimento.</div>}
    {sel && <div className="card" style={{ marginTop: 16 }}>
      <div className="topo"><h3>NC {sel.id} <Situacao s={sel.estado} /></h3><div className="botoes" style={{ marginTop: 0 }}>
        {['ABERTA', 'AGUARDANDO_CORRECAO'].includes(sel.estado) && <button onClick={() => setAcao({ tipo: 'decidir', decisao_mercadoria: sel.decisao_mercadoria ?? 'SUBSTITUIR', valor_abatimento: '', correcao_exigida: sel.correcao_exigida ?? '', prazo_correcao: sel.prazo_correcao ?? hoje() })}>Decidir mercadoria e correção</button>}
        {sel.estado === 'CONTESTADA' && <button onClick={() => setAcao({ tipo: 'responder-contestacao', texto: '' })}>Responder contestação</button>}
        {sel.estado === 'CORRECAO_INFORMADA' && <button className="primario" onClick={() => setAcao({ tipo: 'encerrar', correcao_eficaz: true, texto: '' })}>Verificar correção</button>}
      </div></div>
      {sel.decisao_mercadoria && <p><strong>Mercadoria:</strong> {rotuloCodigo(sel.decisao_mercadoria)}{sel.valor_abatimento ? ` (abatimento ${brl(sel.valor_abatimento)})` : ''} · <strong>Correção exigida:</strong> {sel.correcao_exigida} até {dataBR(sel.prazo_correcao)}</p>}
      {sel.contestacao && <p><strong>Contestação do fornecedor:</strong> {sel.contestacao}{sel.resposta_contestacao && <><br /><strong>Resposta:</strong> {sel.resposta_contestacao}</>}</p>}
      {sel.correcao_informada && <p><strong>Correção informada:</strong> {sel.correcao_informada}</p>}
      <ul className="muted">{(sel.historico ?? []).map((h: any, i: number) => <li key={i}>{new Date(h.em).toLocaleString('pt-BR')} — {h.usuario}: {h.acao}{h.detalhe ? ` (${h.detalhe})` : ''}</li>)}</ul>
    </div>}
    {nova && <Modal titulo="Abrir NC de fornecimento" onFechar={() => setNova(null)}>
      <div className="form">
        <label>OC<select value={nova.ordem_id} onChange={async e => { const id = e.target.value; setNova({ ...nova, ordem_id: id, oc_item_id: '', itens: [] }); if (id) { const d = await api<any>(`/compras/ordens/${id}`).catch(() => null); setNova((x: any) => x && { ...x, itens: d?.itens ?? [] }) } }}><option value="">—</option>{ocs.map(o => <option key={o.id} value={o.id}>{o.numero} · {o.fornecedor}</option>)}</select></label>
        <label>Item<select value={nova.oc_item_id} onChange={e => setNova({ ...nova, oc_item_id: e.target.value })}><option value="">(pedido inteiro)</option>{(nova.itens ?? []).map((i: any) => <option key={i.id} value={i.id}>{i.item} · {i.descricao}</option>)}</select></label>
        <label>Tipo<select value={nova.tipo} onChange={e => setNova({ ...nova, tipo: e.target.value })}>{['AVARIA', 'FALTA', 'QUALIDADE', 'ESPECIFICACAO', 'PRAZO', 'DOCUMENTO'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
        <label>Quantidade<input type="number" value={nova.quantidade} onChange={e => setNova({ ...nova, quantidade: Number(e.target.value) })} /></label>
        <label className="span4">Descrição (15+ caracteres)<textarea rows={3} value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api('/compras/nc-fornecimento', { body: { tipo: nova.tipo, descricao: nova.descricao, quantidade: nova.quantidade, ordem_id: Number(nova.ordem_id), oc_item_id: nova.oc_item_id ? Number(nova.oc_item_id) : null } }))) setNova(null) }}>Abrir</button></div>
    </Modal>}
    {acao && sel && <Modal titulo={rotuloCodigo(acao.tipo.replace('-', '_'))} onFechar={() => setAcao(null)}>
      <div className="form">
        {acao.tipo === 'decidir' && <>
          <label>Mercadoria<select value={acao.decisao_mercadoria} onChange={e => setAcao({ ...acao, decisao_mercadoria: e.target.value })}>{DECISOES.map(d => <option key={d} value={d}>{rotuloCodigo(d)}</option>)}</select></label>
          {acao.decisao_mercadoria === 'ACEITAR_COM_ABATIMENTO' && <label>Abatimento (R$)<input type="number" value={acao.valor_abatimento} onChange={e => setAcao({ ...acao, valor_abatimento: e.target.value })} /></label>}
          <label>Prazo da correção<input type="date" value={acao.prazo_correcao} onChange={e => setAcao({ ...acao, prazo_correcao: e.target.value })} /></label>
          <label className="span4">Correção exigida do fornecedor<textarea rows={2} value={acao.correcao_exigida} onChange={e => setAcao({ ...acao, correcao_exigida: e.target.value })} /></label></>}
        {acao.tipo === 'encerrar' && <label className="check"><input type="checkbox" checked={acao.correcao_eficaz} onChange={e => setAcao({ ...acao, correcao_eficaz: e.target.checked })} />Correção verificada e eficaz (desmarcado devolve ao fornecedor)</label>}
        {acao.tipo !== 'decidir' && <label className="span4">Texto<textarea rows={2} value={acao.texto} onChange={e => setAcao({ ...acao, texto: e.target.value })} /></label>}
      </div>
      <div className="botoes"><button className="primario" onClick={async () => {
        const { tipo, ...d } = acao
        if (await exec(() => api(`/compras/nc-fornecimento/${sel.id}/${tipo}`, { body: { versao: sel.versao, ...d, valor_abatimento: d.valor_abatimento ? Number(d.valor_abatimento) : null } }))) setAcao(null)
      }}>Confirmar</button></div>
    </Modal>}
  </>
}

export function VersoesOrdem() {
  const [ocs, setOcs] = useState<any[]>([])
  const [oc, setOc] = useState<any | null>(null)
  const [versoes, setVersoes] = useState<any[]>([])
  const [rev, setRev] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any>('/compras/ordens?abertas=true').then(r => setOcs(Array.isArray(r) ? r : r.itens ?? [])).catch(e => setErro(e.message)) }, [])
  const carregar = useCallback(async (id: number) => {
    try { setErro(''); setOc(await api(`/compras/ordens/${id}`)); setVersoes(await api<any[]>(`/compras/ordens/${id}/versoes`)) } catch (e: any) { setErro(e.message) }
  }, [])
  return <>
    <div className="topo"><h1>Versões da ordem de compra</h1></div>
    <p className="muted">A versão confirmada pelo fornecedor fica guardada. Revisão posterior só reduz quantidade ou preço, ou muda data, com motivo; aumento exige novo pedido ou aditivo.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><label>OC<select value={oc?.id ?? ''} onChange={e => e.target.value && carregar(Number(e.target.value))}><option value="">Selecione</option>{ocs.map(o => <option key={o.id} value={o.id}>{o.numero} · {o.fornecedor} ({rotuloCodigo(o.status)})</option>)}</select></label>
      {oc?.confirmacao === 'CONFIRMADA' && <button onClick={() => setRev({ motivo: '', itens: Object.fromEntries(oc.itens.map((i: any) => [i.id, { quantidade: i.quantidade, preco_unitario: i.preco_unitario, data_prevista: i.data_prevista ?? '' }])) })}>Revisar</button>}</div>
    {versoes.map(v => <div key={v.numero} className="card" style={{ marginBottom: 12 }}>
      <strong>Versão {v.numero} — {rotuloCodigo(v.origem)}</strong> <span className="muted">{new Date(v.criada_em).toLocaleString('pt-BR')} {v.usuario ?? ''}{v.motivo ? ` · ${v.motivo}` : ''}</span>
      <table><thead><tr><th>Item</th><th>Descrição</th><th className="num">Qtd.</th><th className="num">Preço</th><th>Previsão</th></tr></thead>
        <tbody>{v.itens.map((i: any) => <tr key={i.oc_item_id}><td>{i.item}</td><td>{i.descricao}</td><td className="num">{Number(i.quantidade)}</td><td className="num">{brl(Number(i.preco_unitario))}</td><td>{i.data_prevista ? dataBR(i.data_prevista) : '—'}</td></tr>)}</tbody></table>
    </div>)}
    {oc && versoes.length === 0 && <div className="vazio">OC ainda não confirmada pelo fornecedor.</div>}
    {rev && oc && <Modal titulo={`Revisar OC ${oc.numero}`} onFechar={() => setRev(null)} largo>
      <table><thead><tr><th>Item</th><th>Quantidade</th><th>Preço unitário</th><th>Previsão</th></tr></thead>
        <tbody>{oc.itens.map((i: any) => <tr key={i.id}><td>{i.item} · {i.descricao}</td>
          {(['quantidade', 'preco_unitario', 'data_prevista'] as const).map(k => <td key={k}><input type={k === 'data_prevista' ? 'date' : 'number'} value={rev.itens[i.id][k]}
            onChange={e => setRev({ ...rev, itens: { ...rev.itens, [i.id]: { ...rev.itens[i.id], [k]: e.target.value } } })} /></td>)}</tr>)}</tbody></table>
      <label>Motivo (15+ caracteres)<textarea rows={2} value={rev.motivo} onChange={e => setRev({ ...rev, motivo: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => {
        try {
          await api(`/compras/ordens/${oc.id}/revisoes`, { body: { motivo: rev.motivo, itens: oc.itens.map((i: any) => ({ oc_item_id: i.id, quantidade: Number(rev.itens[i.id].quantidade), preco_unitario: Number(rev.itens[i.id].preco_unitario), data_prevista: rev.itens[i.id].data_prevista || null })) } })
          setRev(null); carregar(oc.id)
        } catch (e: any) { setErro(e.message) }
      }}>Registrar revisão</button></div>
    </Modal>}
  </>
}
