// Transportadoras, rotas e trânsito (claude-1 — fechamento)
import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, num } from '../api'
import Modal from '../components/Modal'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const nn = (v: any) => (v === '' || v === null || v === undefined ? null : Number(v))
const MODAIS = ['RODOVIARIO', 'AEREO', 'FERROVIARIO', 'AQUAVIARIO', 'MULTIMODAL']

export function TransportadorasRotas() {
  const [aba, setAba] = useState<'transito' | 'rotas' | 'transportadoras'>('transito')
  const [transp, setTransp] = useState<any[]>([])
  const [rotas, setRotas] = useState<any[]>([])
  const [transito, setTransito] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [ft, setFt] = useState<any | null>(null)
  const [fr, setFr] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>('/logistica/transportadoras').then(setTransp).catch(e => setErro(e.message))
    api<any[]>('/logistica/rotas').then(setRotas).catch(() => undefined)
    api<any[]>('/logistica/transito').then(setTransito).catch(() => undefined)
  }, [])
  useEffect(() => {
    carregar()
    api<any[]>('/cadastros/parceiros?ativo=true&eh_fornecedor=true').then(setParceiros).catch(() => undefined)
    api<any[]>('/filiais').then(setFiliais).catch(() => undefined)
  }, [carregar])
  const filial = (id: number | null) => filiais.find(f => f.id === id)?.codigo ?? '—'
  const salvarT = () => tentar(() => api(ft.id ? `/logistica/transportadoras/${ft.id}` : '/logistica/transportadoras', { method: ft.id ? 'PUT' : 'POST', body: {
    parceiro_id: nn(ft.parceiro_id), rntrc: ft.rntrc || null, modais: ft.modais, apolice_seguro: ft.apolice_seguro || null,
    validade_seguro: ft.validade_seguro || null, ativa: ft.ativa, observacao: ft.observacao || null } }), setErro, () => { setFt(null); carregar() })
  const salvarR = () => tentar(() => api(fr.id ? `/logistica/rotas/${fr.id}` : '/logistica/rotas', { method: fr.id ? 'PUT' : 'POST', body: {
    codigo: fr.codigo, descricao: fr.descricao, filial_origem_id: nn(fr.filial_origem_id), filial_destino_id: nn(fr.filial_destino_id),
    uf_destino: fr.uf_destino || null, cidade_destino: fr.cidade_destino || null, transportadora_id: nn(fr.transportadora_id),
    modal: fr.modal, prazo_dias: Number(fr.prazo_dias), distancia_km: nn(fr.distancia_km), ativa: fr.ativa } }), setErro, () => { setFr(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Transportadoras, rotas e trânsito</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setFt({ parceiro_id: '', rntrc: '', modais: 'RODOVIARIO', apolice_seguro: '', validade_seguro: '', ativa: true, observacao: '' })}>Nova transportadora</button>
          <button className="primario" onClick={() => setFr({ codigo: '', descricao: '', filial_origem_id: filiais[0]?.id ?? '', filial_destino_id: '', uf_destino: '', cidade_destino: '', transportadora_id: '', modal: 'RODOVIARIO', prazo_dias: 1, distancia_km: '', ativa: true })}>Nova rota</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas">{([['transito', 'Em trânsito'], ['rotas', 'Rotas'], ['transportadoras', 'Transportadoras']] as const).map(([k, t]) =>
        <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{t}</button>)}</div>
      {aba === 'transito' && <div className="tabela"><table><thead><tr><th>Origem</th><th>Nº</th><th>Filial</th><th>Destino</th><th>Rota</th><th>Transportadora</th><th>Saída</th><th>Previsão</th><th>Atraso</th></tr></thead>
        <tbody>{transito.map((x, i) => <tr key={i}><td>{x.origem.replace(/_/g, ' ')}</td><td>{x.numero}</td><td>{filial(x.filial_id)}</td><td>{x.destino}</td><td>{x.rota ?? '—'}</td><td>{x.transportadora ?? '—'}</td>
          <td>{dataBR(x.saida)}</td><td>{dataBR(x.previsao)}</td><td>{x.atrasado ? <span className="alerta">{x.dias_atraso} dia(s)</span> : '—'}</td></tr>)}</tbody></table>
        {transito.length === 0 && <div className="vazio">Nada em trânsito.</div>}</div>}
      {aba === 'rotas' && <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th>Origem</th><th>Destino</th><th>Transportadora</th><th>Modal</th><th className="num">Prazo (dias úteis)</th><th className="num">km</th><th>Ativa</th></tr></thead>
        <tbody>{rotas.map(r => <tr key={r.id} className="clicavel" onClick={() => setFr({ ...r, filial_destino_id: r.filial_destino_id ?? '', uf_destino: r.uf_destino ?? '', cidade_destino: r.cidade_destino ?? '', transportadora_id: r.transportadora_id ?? '', distancia_km: r.distancia_km ?? '' })}>
          <td>{r.codigo}</td><td>{r.descricao}</td><td>{filial(r.filial_origem_id)}</td><td>{r.filial_destino_id ? `filial ${filial(r.filial_destino_id)}` : `${r.cidade_destino ?? ''} ${r.uf_destino ?? ''}`}</td>
          <td>{r.transportadora}</td><td>{r.modal}</td><td className="num">{r.prazo_dias}</td><td className="num">{r.distancia_km ? num(r.distancia_km) : '—'}</td><td>{r.ativa ? 'sim' : 'não'}</td></tr>)}</tbody></table>
        {rotas.length === 0 && <div className="vazio">Nenhuma rota.</div>}</div>}
      {aba === 'transportadoras' && <div className="tabela"><table><thead><tr><th>Transportadora</th><th>CNPJ</th><th>RNTRC</th><th>Modais</th><th>Seguro</th><th>Ativa</th></tr></thead>
        <tbody>{transp.map(t => <tr key={t.id} className="clicavel" onClick={() => setFt({ ...t, rntrc: t.rntrc ?? '', apolice_seguro: t.apolice_seguro ?? '', validade_seguro: t.validade_seguro ?? '', observacao: t.observacao ?? '' })}>
          <td>{t.nome}</td><td>{t.cnpj}</td><td>{t.rntrc ?? '—'}</td><td>{t.modais}</td><td>{t.apolice_seguro ?? '—'} {t.validade_seguro && `até ${dataBR(t.validade_seguro)}`}{t.seguro_vencido && <span className="alerta"> vencido</span>}</td><td>{t.ativa ? 'sim' : 'não'}</td></tr>)}</tbody></table>
        {transp.length === 0 && <div className="vazio">Nenhuma transportadora no cadastro logístico.</div>}</div>}

      {ft && <Modal titulo={ft.id ? 'Transportadora' : 'Nova transportadora'} onFechar={() => setFt(null)}>
        <div className="form">
          <label className="span2">Fornecedor<select value={ft.parceiro_id} onChange={e => setFt({ ...ft, parceiro_id: e.target.value })}><option value="">Selecione…</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>RNTRC<input value={ft.rntrc} onChange={e => setFt({ ...ft, rntrc: e.target.value })} /></label>
          <label>Modais<input value={ft.modais} onChange={e => setFt({ ...ft, modais: e.target.value })} placeholder={MODAIS.join(',')} /></label>
          <label>Apólice de seguro<input value={ft.apolice_seguro} onChange={e => setFt({ ...ft, apolice_seguro: e.target.value })} /></label>
          <label>Validade do seguro<input type="date" value={ft.validade_seguro} onChange={e => setFt({ ...ft, validade_seguro: e.target.value })} /></label>
          <label className="span2">Observação<input value={ft.observacao} onChange={e => setFt({ ...ft, observacao: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={ft.ativa} onChange={e => setFt({ ...ft, ativa: e.target.checked })} /> Ativa</label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvarT}>Salvar</button></div>
      </Modal>}
      {fr && <Modal titulo={fr.id ? `Rota ${fr.codigo}` : 'Nova rota'} largo onFechar={() => setFr(null)}>
        <div className="form">
          <label>Código<input value={fr.codigo} onChange={e => setFr({ ...fr, codigo: e.target.value })} /></label>
          <label className="span3">Descrição<input value={fr.descricao} onChange={e => setFr({ ...fr, descricao: e.target.value })} /></label>
          <label>Filial de origem<select value={fr.filial_origem_id} onChange={e => setFr({ ...fr, filial_origem_id: e.target.value })}>{filiais.map(f => <option key={f.id} value={f.id}>{f.codigo}</option>)}</select></label>
          <label>Filial de destino (transferência)<select value={fr.filial_destino_id} onChange={e => setFr({ ...fr, filial_destino_id: e.target.value })}><option value="">— entregas a clientes —</option>{filiais.map(f => <option key={f.id} value={f.id}>{f.codigo}</option>)}</select></label>
          <label>UF de destino<input maxLength={2} value={fr.uf_destino} onChange={e => setFr({ ...fr, uf_destino: e.target.value.toUpperCase() })} /></label>
          <label>Cidade de destino<input value={fr.cidade_destino} onChange={e => setFr({ ...fr, cidade_destino: e.target.value })} /></label>
          <label className="span2">Transportadora<select value={fr.transportadora_id} onChange={e => setFr({ ...fr, transportadora_id: e.target.value })}><option value="">Frota própria</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>Modal<select value={fr.modal} onChange={e => setFr({ ...fr, modal: e.target.value })}>{MODAIS.map(m => <option key={m}>{m}</option>)}</select></label>
          <label>Prazo (dias úteis)<input type="number" value={fr.prazo_dias} onChange={e => setFr({ ...fr, prazo_dias: e.target.value })} /></label>
          <label>Distância (km)<input type="number" value={fr.distancia_km} onChange={e => setFr({ ...fr, distancia_km: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={fr.ativa} onChange={e => setFr({ ...fr, ativa: e.target.checked })} /> Ativa</label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvarR}>Salvar</button></div>
      </Modal>}
    </>
  )
}
