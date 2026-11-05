// Compras compartilhadas entre filiais da mesma coligada (claude-1 — fechamento)
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { Situacao, tentar } from './compras_comum'
import { pedirTexto } from '../components/Dialogo'

const B = '/compras/compartilhadas'

export function ComprasCompartilhadas() {
  const [lista, setLista] = useState<any[]>([])
  const [candidatas, setCandidatas] = useState<any[]>([])
  const [locais, setLocais] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [nova, setNova] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [rec, setRec] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>(B).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/candidatas`).then(setCandidatas).catch(() => undefined)
  }, [])
  useEffect(() => { carregar(); api<any[]>('/estoque/locais').then(setLocais).catch(() => undefined) }, [carregar])
  const abrir = (id: number) => tentar(async () => setDet(await api(`${B}/${id}`)), setErro)
  const filiaisNova = nova ? Array.from(new Set(candidatas.filter(c => nova.requisicoes.includes(c.id)).map(c => c.filial_id))) : []
  const criar = () => tentar(() => api(B, { body: {
    titulo: nova.titulo, requisicoes: nova.requisicoes,
    destinos: filiaisNova.map(f => ({ filial_id: f, local_id: nova.locais[f] ? Number(nova.locais[f]) : null, data_entrega: nova.datas[f] || null })) } }),
  setErro, (r: any) => { setNova(null); setDet(r); carregar() })
  const receber = () => tentar(() => api(`${B}/${det.id}/recebimentos`, { body: {
    filial_id: Number(rec.filial_id), ordem_id: Number(rec.ordem_id), local_id: rec.local_id ? Number(rec.local_id) : null,
    nota_fiscal: rec.nota_fiscal || null,
    itens: rec.itens.filter((i: any) => Number(i.entregue) > 0).map((i: any) => ({ oc_item_id: i.id, quantidade_entregue: Number(i.entregue), quantidade_aceita: Number(i.aceita) })) } }),
  setErro, () => { setRec(null); abrir(det.id) })
  const cancelar = async () => {
    const motivo = await pedirTexto('Motivo do cancelamento')
    if (motivo) tentar(async () => setDet(await api(`${B}/${det.id}/cancelar`, { body: { motivo } })), setErro, carregar)
  }
  const novoRecebimento = (filial_id: number) => {
    const oc = det.ordens[0]
    setRec({ filial_id, ordem_id: oc?.id ?? '', local_id: '', nota_fiscal: '', itens: (oc?.itens ?? []).map((i: any) => ({ ...i, entregue: '', aceita: '' })) })
  }
  return (
    <>
      <div className="topo"><h1>Compras compartilhadas</h1><button className="primario" onClick={() => setNova({ titulo: '', requisicoes: [], locais: {}, datas: {} })}>Nova compra compartilhada</button></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Uma compra (RFQ/OC) para várias filiais da mesma coligada: cada filial recebe a sua parte e o título da nota é rateado entre elas.</p>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Título</th><th>Filiais</th><th>Requisição</th><th className="num">Estimado</th><th>Situação</th><th>Criada</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className="clicavel" onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.titulo}</td><td>{c.filiais.map((f: any) => f.codigo).join(', ')}</td>
          <td>{c.requisicao_numero} <Situacao s={c.requisicao_status} /></td><td className="num">{brl(c.valor_estimado)}</td><td><Situacao s={c.status} /></td><td>{dataBR(c.criado_em)}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma compra compartilhada.</div>}</div>

      {nova && <Modal titulo="Nova compra compartilhada" largo onFechar={() => setNova(null)}>
        <div className="form"><label className="span4">Título<input value={nova.titulo} onChange={e => setNova({ ...nova, titulo: e.target.value })} /></label></div>
        <h3>Requisições aprovadas (duas ou mais filiais)</h3>
        <div className="tabela"><table><thead><tr><th /><th>Filial</th><th>Nº</th><th>Título</th><th>Itens</th><th>Necessidade</th><th className="num">Estimado</th></tr></thead>
          <tbody>{candidatas.map(c => <tr key={c.id}><td><input type="checkbox" checked={nova.requisicoes.includes(c.id)} onChange={e => setNova({ ...nova, requisicoes: e.target.checked ? [...nova.requisicoes, c.id] : nova.requisicoes.filter((x: number) => x !== c.id) })} /></td>
            <td>{c.filial}</td><td>{c.numero}</td><td>{c.titulo}</td><td>{c.itens.map((i: any) => `${num(i.quantidade, 0)} ${i.unidade} ${i.descricao}`).join('; ')}</td><td>{dataBR(c.data_necessidade)}</td><td className="num">{brl(c.valor_estimado)}</td></tr>)}</tbody></table>
          {candidatas.length === 0 && <div className="vazio">Nenhuma requisição aprovada aguardando compra.</div>}</div>
        {filiaisNova.length > 0 && <><h3>Entrega por filial</h3>
          <div className="form">{filiaisNova.map(f => <div key={f} className="span4 form">
            <label>Filial {candidatas.find(c => c.filial_id === f)?.filial}<select value={nova.locais[f] ?? ''} onChange={e => setNova({ ...nova, locais: { ...nova.locais, [f]: e.target.value } })}><option value="">Local no recebimento</option>{locais.filter(l => l.filial_id === f).map(l => <option key={l.id} value={l.id}>{l.codigo} - {l.descricao}</option>)}</select></label>
            <label>Entrega em<input type="date" value={nova.datas[f] ?? ''} onChange={e => setNova({ ...nova, datas: { ...nova.datas, [f]: e.target.value } })} /></label></div>)}</div></>}
        <div className="botoes"><button className="primario" onClick={criar}>Consolidar</button></div>
      </Modal>}

      {det && <Modal titulo={`Compra compartilhada ${det.numero} — ${det.titulo}`} largo onFechar={() => setDet(null)}>
        <p>Situação <Situacao s={det.status} /> · Requisição consolidada {det.requisicao_numero} <Situacao s={det.requisicao_status} /> · siga a cotação/RFQ e a OC pelo fluxo de compras.</p>
        <h3>Distribuição e entrega por filial</h3>
        <div className="tabela"><table><thead><tr><th>Filial</th><th>Produto</th><th className="num">Pedida</th><th className="num">Recebida</th><th className="num">Em conferência</th><th className="num">Pendente</th><th>Entrega</th><th /></tr></thead>
          <tbody>{det.distribuicao.map((d: any) => <tr key={d.id}><td>{d.filial}</td><td>{d.descricao}</td><td className="num">{num(d.quantidade, 0)} {d.unidade}</td><td className="num">{num(d.recebido, 0)}</td><td className="num">{num(d.em_conferencia, 0)}</td><td className="num">{num(d.pendente, 0)}</td><td>{dataBR(d.data_entrega)}</td>
            <td>{det.ordens.length > 0 && d.pendente > 0 && det.status === 'ATIVA' && <button className="pequeno" onClick={() => novoRecebimento(d.filial_id)}>Receber</button>}</td></tr>)}</tbody></table></div>
        <h3>Ordens de compra</h3>
        <div className="tabela"><table><thead><tr><th>OC</th><th>Situação</th><th className="num">Valor</th></tr></thead>
          <tbody>{det.ordens.map((o: any) => <tr key={o.id}><td>{o.numero}</td><td><Situacao s={o.status} /></td><td className="num">{brl(o.valor_total)}</td></tr>)}</tbody></table>
          {det.ordens.length === 0 && <div className="vazio">OC ainda não emitida.</div>}</div>
        {det.recebimentos.length > 0 && <><h3>Recebimentos por filial</h3>
          <div className="tabela"><table><thead><tr><th>Nº</th><th>Filial</th><th>Situação</th></tr></thead>
            <tbody>{det.recebimentos.map((r: any) => <tr key={r.id}><td>{r.numero}</td><td>{det.filiais.find((f: any) => f.id === r.filial_id)?.codigo}</td><td><Situacao s={r.status} /> {r.status === 'EM_CONFERENCIA' && <span className="muted">aceite em Conferência de recebimento</span>}</td></tr>)}</tbody></table></div></>}
        {det.rateios.length > 0 && <><h3>Rateio do título por filial</h3>
          <div className="tabela"><table><thead><tr><th>Nota</th><th>Filial</th><th className="num">%</th><th className="num">Valor</th><th>Títulos</th></tr></thead>
            <tbody>{det.rateios.map((r: any, i: number) => <tr key={i}><td>{r.nota_id}</td><td>{det.filiais.find((f: any) => f.id === r.filial_id)?.codigo}</td><td className="num">{num(r.percentual)}</td><td className="num">{brl(r.valor)}</td><td>{r.titulos.join(', ')}</td></tr>)}</tbody></table></div></>}
        <div className="botoes">{det.status === 'ATIVA' && det.ordens.length === 0 && <button className="perigo" onClick={cancelar}>Cancelar compra compartilhada</button>}</div>
      </Modal>}

      {rec && <Modal titulo="Recebimento da filial" largo onFechar={() => setRec(null)}>
        <div className="form">
          <label>OC<select value={rec.ordem_id} onChange={e => { const oc = det.ordens.find((o: any) => o.id === Number(e.target.value)); setRec({ ...rec, ordem_id: e.target.value, itens: (oc?.itens ?? []).map((i: any) => ({ ...i, entregue: '', aceita: '' })) }) }}>{det.ordens.map((o: any) => <option key={o.id} value={o.id}>{o.numero}</option>)}</select></label>
          <label>Local<select value={rec.local_id} onChange={e => setRec({ ...rec, local_id: e.target.value })}><option value="">o da distribuição</option>{locais.filter(l => l.filial_id === rec.filial_id).map(l => <option key={l.id} value={l.id}>{l.codigo} - {l.descricao}</option>)}</select></label>
          <label>Nota/romaneio<input value={rec.nota_fiscal} onChange={e => setRec({ ...rec, nota_fiscal: e.target.value })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th>Item</th><th>Descrição</th><th className="num">Entregue</th><th className="num">Aceita</th></tr></thead>
          <tbody>{rec.itens.map((i: any, k: number) => <tr key={i.id}><td>{i.item}</td><td>{i.descricao}</td>
            <td className="num"><input type="number" value={i.entregue} style={{ width: 90 }} onChange={e => setRec({ ...rec, itens: rec.itens.map((x: any, j: number) => j === k ? { ...x, entregue: e.target.value, aceita: x.aceita || e.target.value } : x) })} /></td>
            <td className="num"><input type="number" value={i.aceita} style={{ width: 90 }} onChange={e => setRec({ ...rec, itens: rec.itens.map((x: any, j: number) => j === k ? { ...x, aceita: e.target.value } : x) })} /></td></tr>)}</tbody></table></div>
        <div className="botoes"><button className="primario" onClick={receber}>Registrar recebimento</button></div>
      </Modal>}
    </>
  )
}
