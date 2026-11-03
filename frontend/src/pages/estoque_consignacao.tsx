// Consignação recebida e enviada (claude-1 — fechamento)
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { rotuloCodigo } from '../rotulos'

const B = '/estoque/consignacoes'
async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: (r: any) => void) {
  try { setErro(''); const r = await f(); depois?.(r) } catch (e: any) { setErro(e.message) }
}
const Situacao = ({ s }: { s?: string | null }) => s ? <span className={`status ${s === 'ENCERRADA' ? 'FATURADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span> : null
const OPERACOES: Record<string, [string, string, boolean][]> = {
  // [rota, rótulo, exige NF do parceiro]
  ENVIADA: [['retorno', 'Retorno ao estoque', false], ['faturamento', 'Faturar o vendido', false]],
  RECEBIDA: [['compra', 'Compra / uso (NF do consignante)', true], ['devolucao', 'Devolver ao consignante', false]],
}

export function Consignacoes() {
  const [tipo, setTipo] = useState<'ENVIADA' | 'RECEBIDA'>('ENVIADA')
  const [lista, setLista] = useState<any[]>([])
  const [saldos, setSaldos] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [locais, setLocais] = useState<any[]>([])
  const [condicoes, setCondicoes] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [nova, setNova] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [op, setOp] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>(`${B}?tipo=${tipo}`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/saldos?tipo=${tipo}`).then(setSaldos).catch(() => undefined)
  }, [tipo])
  useEffect(carregar, [carregar])
  useEffect(() => {
    api<any[]>('/cadastros/parceiros?ativo=true').then(setParceiros).catch(() => undefined)
    api<any[]>('/cadastros/produtos').then(setProdutos).catch(() => undefined)
    api<any[]>('/estoque/locais').then(setLocais).catch(() => undefined)
    api<any[]>('/cadastros/condicoes-pagamento?ativo=true').then(setCondicoes).catch(() => undefined)
  }, [])
  const abrir = (id: number) => tentar(async () => setDet(await api(`${B}/${id}`)), setErro)
  const doc = (d: any) => d.numero ? { numero: Number(d.numero), serie: d.serie || '1', chave_acesso: d.chave || null } : null
  const criar = () => tentar(() => api(B, { body: {
    tipo, parceiro_id: Number(nova.parceiro_id), local_id: Number(nova.local_id), prazo: nova.prazo || null,
    condicao_pagamento_id: nova.condicao_pagamento_id ? Number(nova.condicao_pagamento_id) : null,
    observacao: nova.observacao || null, documento: tipo === 'RECEBIDA' ? doc(nova) : null,
    itens: nova.itens.filter((i: any) => i.produto_id).map((i: any) => ({ produto_id: Number(i.produto_id), quantidade: Number(i.quantidade), preco_unitario: Number(i.preco_unitario) })) } }),
  setErro, (r: any) => { setNova(null); setDet(r); carregar() })
  const executar = () => tentar(() => api(`${B}/${det.id}/${op.rota}`, { body: {
    documento: op.exigeNf ? doc(op) : null, consumir: op.consumir,
    itens: op.itens.filter((i: any) => Number(i.quantidade) > 0).map((i: any) => ({ item_id: i.id, quantidade: Number(i.quantidade), preco_unitario: i.preco ? Number(i.preco) : null })) } }),
  setErro, (r: any) => { setOp(null); setDet(r); carregar() })
  const linhaNf = (o: any, set: (x: any) => void) => <>
    <label>NF nº<input value={o.numero ?? ''} onChange={e => set({ ...o, numero: e.target.value })} /></label>
    <label>Série<input value={o.serie ?? '1'} onChange={e => set({ ...o, serie: e.target.value })} /></label>
    <label className="span2">Chave de acesso<input value={o.chave ?? ''} onChange={e => set({ ...o, chave: e.target.value })} /></label></>
  return (
    <>
      <div className="topo"><h1>Consignação</h1><button className="primario" onClick={() => setNova({ parceiro_id: '', local_id: '', prazo: '', condicao_pagamento_id: '', observacao: '', itens: [{ produto_id: '', quantidade: 1, preco_unitario: '' }] })}>Nova {tipo === 'ENVIADA' ? 'remessa' : 'entrada'}</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas"><button className={tipo === 'ENVIADA' ? 'ativa' : ''} onClick={() => setTipo('ENVIADA')}>Enviada (nosso estoque em terceiros)</button>
        <button className={tipo === 'RECEBIDA' ? 'ativa' : ''} onClick={() => setTipo('RECEBIDA')}>Recebida (estoque de terceiros conosco)</button></div>
      <p className="muted">{tipo === 'ENVIADA' ? 'Remessa 5917/6917 move o estoque para o local "em poder de terceiros"; retorno 1918/2918 volta; o vendido é faturado com 5114/6114.' : 'A entrada 1917/2917 não entra no estoque valorizado; o uso ou a compra gera a NF de compra 1113/2113 com título; o resto volta com 5918/6918.'}</p>
      <h3>Saldo por parceiro</h3>
      <div className="tabela"><table><thead><tr><th>Parceiro</th><th>Produto</th><th className="num">Quantidade</th><th className="num">Valor</th><th>Consignações</th></tr></thead>
        <tbody>{saldos.map((s, i) => <tr key={i}><td>{s.parceiro}</td><td>{s.produto} {s.descricao}</td><td className="num">{num(s.quantidade)}</td><td className="num">{brl(s.valor)}</td><td>{s.consignacoes.join(', ')}</td></tr>)}</tbody></table>
        {saldos.length === 0 && <div className="vazio">Sem saldo em consignação.</div>}</div>
      <h3>Consignações</h3>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Parceiro</th><th>Data</th><th>Prazo</th><th className="num">Saldo</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className="clicavel" onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.parceiro}</td><td>{dataBR(c.data)}</td><td>{dataBR(c.prazo)}{c.vencida && <span className="alerta"> vencida</span>}</td><td className="num">{brl(c.saldo_valor)}</td><td><Situacao s={c.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma consignação {tipo.toLowerCase()}.</div>}</div>

      {nova && <Modal titulo={tipo === 'ENVIADA' ? 'Remessa em consignação' : 'Entrada em consignação'} largo onFechar={() => setNova(null)}>
        <div className="form">
          <label className="span2">{tipo === 'ENVIADA' ? 'Cliente (consignatário)' : 'Fornecedor (consignante)'}<select value={nova.parceiro_id} onChange={e => setNova({ ...nova, parceiro_id: e.target.value })}><option value="">Selecione…</option>{parceiros.filter(p => tipo === 'ENVIADA' ? p.eh_cliente : p.eh_fornecedor).map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>Local<select value={nova.local_id} onChange={e => setNova({ ...nova, local_id: e.target.value })}><option value="">Selecione…</option>{locais.filter(l => l.codigo !== 'CSG-TERC').map(l => <option key={l.id} value={l.id}>{l.codigo} - {l.descricao}</option>)}</select></label>
          <label>Prazo<input type="date" value={nova.prazo} onChange={e => setNova({ ...nova, prazo: e.target.value })} /></label>
          <label>Condição (faturamento/compra)<select value={nova.condicao_pagamento_id} onChange={e => setNova({ ...nova, condicao_pagamento_id: e.target.value })}><option value="">—</option>{condicoes.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="span3">Observação<input value={nova.observacao} onChange={e => setNova({ ...nova, observacao: e.target.value })} /></label>
          {tipo === 'RECEBIDA' && linhaNf(nova, setNova)}
        </div>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Quantidade</th><th className="num">Preço</th><th /></tr></thead>
          <tbody>{nova.itens.map((i: any, k: number) => <tr key={k}>
            <td><select value={i.produto_id} onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, j: number) => j === k ? { ...x, produto_id: e.target.value } : x) })}><option value="">Selecione…</option>{produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} - {p.descricao}</option>)}</select></td>
            <td className="num"><input type="number" value={i.quantidade} style={{ width: 90 }} onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, j: number) => j === k ? { ...x, quantidade: e.target.value } : x) })} /></td>
            <td className="num"><input type="number" value={i.preco_unitario} style={{ width: 90 }} onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, j: number) => j === k ? { ...x, preco_unitario: e.target.value } : x) })} /></td>
            <td><button className="pequeno perigo" onClick={() => setNova({ ...nova, itens: nova.itens.filter((_: any, j: number) => j !== k) })}>Remover</button></td></tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setNova({ ...nova, itens: [...nova.itens, { produto_id: '', quantidade: 1, preco_unitario: '' }] })}>Incluir item</button>
          <button className="primario" onClick={criar}>{tipo === 'ENVIADA' ? 'Emitir remessa' : 'Registrar entrada'}</button></div>
      </Modal>}

      {det && <Modal titulo={`Consignação ${det.tipo.toLowerCase()} ${det.numero} — ${det.parceiro}`} largo onFechar={() => setDet(null)}>
        <p><Situacao s={det.status} /> · desde {dataBR(det.data)}{det.prazo ? ` · prazo ${dataBR(det.prazo)}` : ''} · saldo {brl(det.saldo_valor)}</p>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Consignado</th><th className="num">Preço</th><th className="num">Devolvido</th><th className="num">{det.tipo === 'ENVIADA' ? 'Faturado' : 'Comprado/usado'}</th><th className="num">Saldo</th></tr></thead>
          <tbody>{det.itens.map((i: any) => <tr key={i.id}><td>{i.codigo} {i.descricao}</td><td className="num">{num(i.quantidade)}</td><td className="num">{brl(i.preco_unitario)}</td><td className="num">{num(i.devolvida)}</td><td className="num">{num(i.faturada)}</td><td className="num">{num(i.saldo)}</td></tr>)}</tbody></table></div>
        <h3>Operações</h3>
        <div className="tabela"><table><thead><tr><th>Quando</th><th>Operação</th><th className="num">Qtd</th><th className="num">Valor</th><th>Documento</th></tr></thead>
          <tbody>{det.eventos.map((e: any, k: number) => <tr key={k}><td>{dataBR(e.em)}</td><td>{e.operacao}</td><td className="num">{num(e.quantidade)}</td><td className="num">{brl(e.valor)}</td><td>{e.movimento_id ? `movimento ${e.movimento_id}` : '—'}{e.observacao ? ` · ${e.observacao}` : ''}</td></tr>)}</tbody></table></div>
        {det.status === 'ABERTA' && <div className="botoes">{OPERACOES[det.tipo].map(([rota, rotulo, exigeNf]) =>
          <button key={rota} onClick={() => setOp({ rota, rotulo, exigeNf, consumir: false, serie: '1', itens: det.itens.filter((i: any) => i.saldo > 0).map((i: any) => ({ ...i, quantidade: '', preco: '' })) })}>{rotulo}</button>)}</div>}
      </Modal>}

      {op && <Modal titulo={op.rotulo} largo onFechar={() => setOp(null)}>
        {op.exigeNf && <div className="form">{linhaNf(op, setOp)}</div>}
        {op.rota === 'compra' && <label className="check"><input type="checkbox" checked={op.consumir} onChange={e => setOp({ ...op, consumir: e.target.checked })} /> Uso (o material entra e já sai como consumo)</label>}
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Saldo</th><th className="num">Quantidade</th>{['faturamento', 'compra'].includes(op.rota) && <th className="num">Preço (vazio = consignação)</th>}</tr></thead>
          <tbody>{op.itens.map((i: any, k: number) => <tr key={i.id}><td>{i.codigo} {i.descricao}</td><td className="num">{num(i.saldo)}</td>
            <td className="num"><input type="number" value={i.quantidade} style={{ width: 90 }} onChange={e => setOp({ ...op, itens: op.itens.map((x: any, j: number) => j === k ? { ...x, quantidade: e.target.value } : x) })} /></td>
            {['faturamento', 'compra'].includes(op.rota) && <td className="num"><input type="number" value={i.preco} style={{ width: 90 }} onChange={e => setOp({ ...op, itens: op.itens.map((x: any, j: number) => j === k ? { ...x, preco: e.target.value } : x) })} /></td>}</tr>)}</tbody></table></div>
        <div className="botoes"><button className="primario" onClick={executar}>Confirmar</button></div>
      </Modal>}
    </>
  )
}
