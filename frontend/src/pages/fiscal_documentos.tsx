import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, getToken, hoje } from '../api'
import Modal from '../components/Modal'
import { avisar, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useLista<T = any>(caminho: string) {
  const [itens, setItens] = useState<T[]>([])
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => { api<T[]>(caminho).then(setItens).catch(e => setErro(e.message)) }, [caminho])
  useEffect(recarregar, [recarregar])
  return { itens, recarregar, erro }
}
async function abrir(caminho: string) {
  const r = await fetch(`/api${caminho}`, { headers: { Authorization: `Bearer ${getToken()}` } })
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? 'Falha ao abrir')
  window.open(URL.createObjectURL(await r.blob()), '_blank')
}
const Est = ({ e }: { e: string }) => <span className={`status ${['AUTORIZADO', 'AUTORIZADA', 'ENCERRADO', 'ENCERRADA'].includes(e) ? 'FATURADO' : ['CANCELADO', 'REJEITADO', 'REJEITADA'].includes(e) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(e)}</span>
const Acoes = ({ base, id, setErro }: { base: string; id: number; setErro: (m: string) => void }) => <>
  <button className="pequeno" onClick={() => tentar(() => abrir(`${base}/${id}/pdf`), setErro)}>PDF</button>
  <button className="pequeno" onClick={() => tentar(() => abrir(`${base}/${id}/xml`), setErro)}>XML</button></>
const pedirJust = async (): Promise<string | null> => {
  const j = await pedirTexto('Justificativa (15 a 255 caracteres):')
  return j && j.trim().length >= 15 ? j : (j ? ((await avisar('Mínimo de 15 caracteres')), null) : null)
}
const usePart = () => useLista<any>('/cadastros/parceiros?ativo=true').itens

// ---- NFC-e: PDV ---------------------------------------------------------------------------------

const FORMAS = [['01', 'Dinheiro'], ['03', 'Cartão de crédito'], ['04', 'Cartão de débito'], ['17', 'Pix'], ['05', 'Crédito loja'], ['99', 'Outros']]

export function NFCe() {
  const produtos = useLista<any>('/cadastros/produtos?ativo=true').itens
  const lista = useLista('/fiscal/nfce')
  const [cfg, setCfg] = useState<any | null>(null)
  const [editCfg, setEditCfg] = useState<any | null>(null)
  const [venda, setVenda] = useState<any>({ pdv: 'CX01', cpf_cnpj: '', nome: '', itens: [], pagamentos: [{ forma: '01', valor: '' }], contingencia: false, justificativa_contingencia: '' })
  const [busca, setBusca] = useState({ produto_id: '', quantidade: 1 })
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const tipos = useLista<any>('/movimentos/tipos').itens
  const condicoes = useLista<any>('/cadastros/condicoes-pagamento').itens
  const contas = useLista<any>('/financeiro/contas').itens
  const parceiros = usePart()
  useEffect(() => { api('/fiscal/nfce/config').then(setCfg).catch(() => undefined) }, [])
  const total = venda.itens.reduce((s: number, i: any) => s + i.quantidade * i.preco, 0)
  const pago = venda.pagamentos.reduce((s: number, p: any) => s + Number(p.valor || 0), 0)
  const add = () => {
    const p = produtos.find(x => x.id === Number(busca.produto_id)); if (!p) return
    setVenda({ ...venda, itens: [...venda.itens, { produto_id: p.id, descricao: `${p.codigo} ${p.descricao}`, quantidade: Number(busca.quantidade), preco: Number(p.preco_venda) }] })
    setBusca({ produto_id: '', quantidade: 1 })
  }
  const vender = () => tentar(async () => {
    const r: any = await api('/fiscal/nfce/vendas', { body: {
      pdv: venda.pdv, cpf_cnpj: venda.cpf_cnpj || null, nome: venda.nome || null, contingencia: venda.contingencia,
      justificativa_contingencia: venda.contingencia ? venda.justificativa_contingencia : null,
      itens: venda.itens.map((i: any) => ({ produto_id: i.produto_id, quantidade: i.quantidade, preco_unitario: i.preco })),
      pagamentos: venda.pagamentos.filter((p: any) => Number(p.valor) > 0).map((p: any) => ({ forma: p.forma, valor: Number(p.valor) })) } })
    setMsg(`NFC-e ${r.numero} ${r.status_nfe.toLowerCase()}${r.pagamentos.some((p: any) => p.troco) ? ` · troco ${brl(r.pagamentos.reduce((s: number, p: any) => s + Number(p.troco), 0))}` : ''}`)
    setVenda({ ...venda, cpf_cnpj: '', nome: '', itens: [], pagamentos: [{ forma: '01', valor: '' }] })
    await abrir(`/fiscal/nfce/${r.id}/danfe`)
  }, setErro, lista.recarregar)
  return (
    <>
      <div className="topo"><h1>NFC-e — PDV</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => tentar(async () => { const r: any[] = await api('/fiscal/nfce/contingencia/transmitir', { method: 'POST' }); setMsg(`${r.length} NFC-e de contingência transmitida(s).`) }, setErro, lista.recarregar)}>Transmitir contingência</button>
          <button onClick={() => setEditCfg({ tipo_movimento_id: cfg?.tipo_movimento_id ?? '', condicao_id: cfg?.condicao_id ?? '', conta_caixa_id: cfg?.conta_caixa_id ?? '', parceiro_consumidor_id: cfg?.parceiro_consumidor_id ?? '', csc_id: cfg?.csc_id ?? '000001', csc: '', versao_qrcode: cfg?.versao_qrcode ?? '2', url_qrcode: cfg?.url_qrcode ?? '', url_consulta: cfg?.url_consulta ?? '' })}>Configuração</button></div></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      {!cfg && <div className="aviso">Configure a NFC-e da filial: tipo de movimento modelo 65, condição à vista, caixa, consumidor genérico e o CSC da SEFAZ.</div>}
      <div className="card form">
        <label>PDV<input value={venda.pdv} onChange={e => setVenda({ ...venda, pdv: e.target.value })} /></label>
        <label>CPF/CNPJ do consumidor<input value={venda.cpf_cnpj} onChange={e => setVenda({ ...venda, cpf_cnpj: e.target.value })} /></label>
        <label className="span2">Nome<input value={venda.nome} onChange={e => setVenda({ ...venda, nome: e.target.value })} /></label>
        <label className="span3">Produto<select value={busca.produto_id} onChange={e => setBusca({ ...busca, produto_id: e.target.value })}><option value="">—</option>{produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} {p.descricao} · {brl(p.preco_venda)}</option>)}</select></label>
        <label>Qtde<input type="number" value={busca.quantidade} onChange={e => setBusca({ ...busca, quantidade: Number(e.target.value) })} /></label>
        <div className="span4 botoes"><button onClick={add}>Adicionar item</button></div>
        <div className="span4 tabela"><table><thead><tr><th>Item</th><th className="num">Qtde</th><th className="num">Preço</th><th className="num">Total</th><th></th></tr></thead>
          <tbody>{venda.itens.map((i: any, n: number) => <tr key={n}><td>{i.descricao}</td><td className="num">{i.quantidade}</td><td className="num">{brl(i.preco)}</td><td className="num">{brl(i.quantidade * i.preco)}</td>
            <td><button className="pequeno" onClick={() => setVenda({ ...venda, itens: venda.itens.filter((_: any, j: number) => j !== n) })}>×</button></td></tr>)}</tbody></table></div>
        <div className="span4"><strong>Total {brl(total)}</strong> · pago {brl(pago)}{pago > total && ` · troco ${brl(pago - total)}`}</div>
        {venda.pagamentos.map((p: any, n: number) => <div key={n} className="span4" style={{ display: 'flex', gap: 8 }}>
          <select value={p.forma} onChange={e => setVenda({ ...venda, pagamentos: venda.pagamentos.map((x: any, j: number) => j === n ? { ...x, forma: e.target.value } : x) })}>{FORMAS.map(([c, d]) => <option key={c} value={c}>{d}</option>)}</select>
          <input type="number" step="0.01" placeholder="valor" value={p.valor} onChange={e => setVenda({ ...venda, pagamentos: venda.pagamentos.map((x: any, j: number) => j === n ? { ...x, valor: e.target.value } : x) })} />
          {n === venda.pagamentos.length - 1 && <button onClick={() => setVenda({ ...venda, pagamentos: [...venda.pagamentos, { forma: '03', valor: '' }] })}>+ forma</button>}</div>)}
        <label className="check"><input type="checkbox" checked={venda.contingencia} onChange={e => setVenda({ ...venda, contingencia: e.target.checked })} /> Contingência off-line</label>
        {venda.contingencia && <label className="span3">Justificativa<input value={venda.justificativa_contingencia} onChange={e => setVenda({ ...venda, justificativa_contingencia: e.target.value })} /></label>}
        <div className="span4 botoes"><button className="primario" disabled={!venda.itens.length} onClick={vender}>Finalizar venda</button></div>
      </div>
      <h2>Emitidas</h2>
      <div className="tabela"><table><thead><tr><th>Número</th><th>Data</th><th>PDV</th><th>Consumidor</th><th className="num">Total</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.itens.map((n: any) => <tr key={n.id}><td>{n.numero}{n.contingencia && ' (contingência)'}</td><td>{dataBR(n.data)}</td><td>{n.pdv}</td><td>{n.consumidor ?? 'não identificado'}</td>
          <td className="num">{brl(n.valor_total)}</td><td><Est e={n.status_nfe} /></td>
          <td className="acoes"><button className="pequeno" onClick={() => tentar(() => abrir(`/fiscal/nfce/${n.id}/danfe`), setErro)}>DANFE</button></td></tr>)}</tbody></table></div>

      {editCfg && <Modal titulo="Configuração da NFC-e" onFechar={() => setEditCfg(null)} largo>
        <div className="form">
          <label className="span2">Tipo de movimento (modelo 65)<select value={editCfg.tipo_movimento_id} onChange={e => setEditCfg({ ...editCfg, tipo_movimento_id: Number(e.target.value) })}><option value="">—</option>{tipos.filter(t => t.modelo === '65').map(t => <option key={t.id} value={t.id}>{t.codigo} {t.descricao}</option>)}</select></label>
          <label className="span2">Condição à vista<select value={editCfg.condicao_id} onChange={e => setEditCfg({ ...editCfg, condicao_id: Number(e.target.value) })}><option value="">—</option>{condicoes.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="span2">Caixa do PDV<select value={editCfg.conta_caixa_id} onChange={e => setEditCfg({ ...editCfg, conta_caixa_id: Number(e.target.value) })}><option value="">—</option>{contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="span2">Consumidor genérico<select value={editCfg.parceiro_consumidor_id} onChange={e => setEditCfg({ ...editCfg, parceiro_consumidor_id: Number(e.target.value) })}><option value="">—</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>Id do CSC<input value={editCfg.csc_id} onChange={e => setEditCfg({ ...editCfg, csc_id: e.target.value })} /></label>
          <label className="span2">CSC (vazio = manter)<input type="password" value={editCfg.csc} onChange={e => setEditCfg({ ...editCfg, csc: e.target.value })} /></label>
          <label>QR Code<select value={editCfg.versao_qrcode} onChange={e => setEditCfg({ ...editCfg, versao_qrcode: e.target.value })}><option value="2">v2 (CSC)</option><option value="3">v3 (NT 2025.001)</option></select></label>
          <label className="span2">URL do QR Code (vazio = padrão AM)<input value={editCfg.url_qrcode} onChange={e => setEditCfg({ ...editCfg, url_qrcode: e.target.value })} /></label>
          <label className="span2">URL de consulta<input value={editCfg.url_consulta} onChange={e => setEditCfg({ ...editCfg, url_consulta: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => setCfg(await api('/fiscal/nfce/config', { method: 'PUT', body: { ...editCfg, csc: editCfg.csc || null, url_qrcode: editCfg.url_qrcode || null, url_consulta: editCfg.url_consulta || null } })), setErro, () => setEditCfg(null))}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- NFS-e ---------------------------------------------------------------------------------------

export function NFSe() {
  const lista = useLista('/fiscal/nfse')
  const parceiros = usePart()
  const [form, setForm] = useState<any | null>(null)
  const [calc, setCalc] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const vazio = { competencia: hoje(), tomador_id: '', municipio_prestacao: '', codigo_tributacao_nacional: '', discriminacao: '', valor_servico: '', aliquota_iss: 2, iss_retido: false,
    deducoes: 0, desconto_incondicionado: 0, retencao_pis: 0, retencao_cofins: 0, retencao_csll: 0, retencao_irrf: 0, retencao_inss: 0, vencimento: hoje(30) }
  const corpo = () => ({ ...form, tomador_id: Number(form.tomador_id), valor_servico: Number(form.valor_servico), aliquota_iss: Number(form.aliquota_iss),
    ...Object.fromEntries(['deducoes', 'desconto_incondicionado', 'retencao_pis', 'retencao_cofins', 'retencao_csll', 'retencao_irrf', 'retencao_inss'].map(k => [k, Number(form[k] || 0)])) })
  return (
    <>
      <div className="topo"><h1>NFS-e (padrão nacional)</h1><button className="primario" onClick={() => setForm({ ...vazio })}>Nova NFS-e</button></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">DPS assinada (RSA-SHA256) e enviada ao Ambiente Nacional da NFS-e. Autorizada, gera o título a receber pelo valor líquido (serviço − ISS retido − retenções federais).</p>
      <div className="tabela"><table><thead><tr><th>NFS-e</th><th>DPS</th><th>Competência</th><th>Serviço</th><th className="num">Valor</th><th className="num">ISS</th><th className="num">Líquido</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.itens.map((n: any) => <tr key={n.id}><td>{n.numero_nfse ?? '—'}</td><td>{n.serie}/{n.numero_dps}</td><td>{dataBR(n.competencia)}</td><td>{n.codigo_tributacao_nacional} · {n.discriminacao.slice(0, 40)}</td>
          <td className="num">{brl(n.valor_servico)}</td><td className="num">{brl(n.valor_iss)}{n.iss_retido && ' (retido)'}</td><td className="num">{brl(n.valor_liquido)}</td><td><Est e={n.estado} /></td>
          <td className="acoes"><Acoes base="/fiscal/nfse" id={n.id} setErro={setErro} />
            {['RASCUNHO', 'REJEITADO'].includes(n.estado) && <button className="pequeno primario" onClick={() => tentar(() => api(`/fiscal/nfse/${n.id}/emitir`, { method: 'POST' }), setErro, lista.recarregar)}>Emitir</button>}
            {n.estado === 'AUTORIZADO' && <button className="pequeno" onClick={async () => { const j = await pedirJust(); if (j) tentar(() => api(`/fiscal/nfse/${n.id}/cancelar`, { body: { justificativa: j, codigo_motivo: 1 } }), setErro, lista.recarregar) }}>Cancelar</button>}</td></tr>)}</tbody></table>
        {lista.itens.length === 0 && <div className="vazio">Nenhuma NFS-e.</div>}</div>
      {form && <Modal titulo="Nova NFS-e" onFechar={() => { setForm(null); setCalc(null) }} largo>
        <div className="form">
          <label className="span2">Tomador<select value={form.tomador_id} onChange={e => setForm({ ...form, tomador_id: e.target.value })}><option value="">—</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>Competência<input type="date" value={form.competencia} onChange={e => setForm({ ...form, competencia: e.target.value })} /></label>
          <label>Município da prestação (IBGE)<input value={form.municipio_prestacao} maxLength={7} onChange={e => setForm({ ...form, municipio_prestacao: e.target.value })} /></label>
          <label>Código de tributação nacional<input value={form.codigo_tributacao_nacional} maxLength={6} placeholder="ex.: 010101" onChange={e => setForm({ ...form, codigo_tributacao_nacional: e.target.value })} /></label>
          <label className="span3">Discriminação<input value={form.discriminacao} onChange={e => setForm({ ...form, discriminacao: e.target.value })} /></label>
          <label>Valor do serviço<input type="number" value={form.valor_servico} onChange={e => setForm({ ...form, valor_servico: e.target.value })} /></label>
          <label>Alíquota ISS (%)<input type="number" value={form.aliquota_iss} onChange={e => setForm({ ...form, aliquota_iss: e.target.value })} /></label>
          <label>Deduções<input type="number" value={form.deducoes} onChange={e => setForm({ ...form, deducoes: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.iss_retido} onChange={e => setForm({ ...form, iss_retido: e.target.checked })} /> ISS retido pelo tomador</label>
          {['retencao_pis', 'retencao_cofins', 'retencao_csll', 'retencao_irrf', 'retencao_inss'].map(k => <label key={k}>{k.replace('retencao_', 'Retenção ').toUpperCase()}<input type="number" value={form[k]} onChange={e => setForm({ ...form, [k]: e.target.value })} /></label>)}
          <label>Vencimento<input type="date" value={form.vencimento} onChange={e => setForm({ ...form, vencimento: e.target.value })} /></label>
        </div>
        {calc && <p>Base do ISS {brl(calc.base_iss)} · ISS {brl(calc.valor_iss)} · <strong>líquido {brl(calc.valor_liquido)}</strong></p>}
        <div className="botoes"><button onClick={() => tentar(async () => setCalc(await api('/fiscal/nfse/calcular', { body: corpo() })), setErro)}>Calcular</button>
          <button className="primario" onClick={() => tentar(() => api('/fiscal/nfse', { body: corpo() }), setErro, () => { setForm(null); setCalc(null); lista.recarregar() })}>Emitir</button></div>
      </Modal>}
    </>
  )
}

// ---- CT-e -----------------------------------------------------------------------------------------

export function CTe() {
  const lista = useLista('/fiscal/cte')
  const parceiros = usePart()
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const vazio = { cfop: '5353', remetente_id: '', destinatario_id: '', tomador: 0, municipio_inicio: '', uf_inicio: '', municipio_fim: '', uf_fim: '', valor_prestacao: '', valor_receber: '',
    componentes: [{ nome: 'FRETE PESO', valor: '' }], cst_icms: '00', aliquota_icms: 12, valor_carga: '', produto_predominante: '', peso_kg: '', documentos: [{ chave: '' }], rntrc: '', placa: '' }
  const n = (v: any) => Number(v || 0)
  return (
    <>
      <div className="topo"><h1>CT-e</h1><button className="primario" onClick={() => setForm({ ...vazio })}>Novo CT-e</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>CFOP</th><th>Trajeto</th><th className="num">Prestação</th><th className="num">ICMS</th><th>NF-e</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.itens.map((c: any) => <tr key={c.id}><td>{c.numero}</td><td>{c.cfop}</td><td>{c.uf_inicio} → {c.uf_fim}</td><td className="num">{brl(c.valor_prestacao)}</td><td className="num">{brl(c.valor_icms)}</td><td>{c.documentos.length}</td><td><Est e={c.estado} /></td>
          <td className="acoes"><Acoes base="/fiscal/cte" id={c.id} setErro={setErro} />
            {['RASCUNHO', 'REJEITADO'].includes(c.estado) && <button className="pequeno primario" onClick={() => tentar(() => api(`/fiscal/cte/${c.id}/emitir`, { method: 'POST' }), setErro, lista.recarregar)}>Emitir</button>}
            {c.estado === 'AUTORIZADO' && <button className="pequeno" onClick={async () => { const j = await pedirJust(); if (j) tentar(() => api(`/fiscal/cte/${c.id}/cancelar`, { body: { justificativa: j } }), setErro, lista.recarregar) }}>Cancelar</button>}</td></tr>)}</tbody></table>
        {lista.itens.length === 0 && <div className="vazio">Nenhum CT-e.</div>}</div>
      {form && <Modal titulo="Novo CT-e (rodoviário)" onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>CFOP<input value={form.cfop} onChange={e => setForm({ ...form, cfop: e.target.value })} /></label>
          <label className="span2">Remetente<select value={form.remetente_id} onChange={e => setForm({ ...form, remetente_id: e.target.value })}><option value="">—</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>Tomador<select value={form.tomador} onChange={e => setForm({ ...form, tomador: Number(e.target.value) })}><option value={0}>Remetente</option><option value={3}>Destinatário</option></select></label>
          <label className="span2">Destinatário<select value={form.destinatario_id} onChange={e => setForm({ ...form, destinatario_id: e.target.value })}><option value="">—</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>Município início (IBGE)<input value={form.municipio_inicio} onChange={e => setForm({ ...form, municipio_inicio: e.target.value })} /></label>
          <label>UF início<input value={form.uf_inicio} maxLength={2} onChange={e => setForm({ ...form, uf_inicio: e.target.value.toUpperCase() })} /></label>
          <label>Município fim (IBGE)<input value={form.municipio_fim} onChange={e => setForm({ ...form, municipio_fim: e.target.value })} /></label>
          <label>UF fim<input value={form.uf_fim} maxLength={2} onChange={e => setForm({ ...form, uf_fim: e.target.value.toUpperCase() })} /></label>
          <label>Valor da prestação<input type="number" value={form.valor_prestacao} onChange={e => setForm({ ...form, valor_prestacao: e.target.value, valor_receber: e.target.value })} /></label>
          <label>Alíquota ICMS<input type="number" value={form.aliquota_icms} onChange={e => setForm({ ...form, aliquota_icms: e.target.value })} /></label>
          <label>RNTRC<input value={form.rntrc} maxLength={8} onChange={e => setForm({ ...form, rntrc: e.target.value })} /></label>
          <label>Placa<input value={form.placa} maxLength={7} onChange={e => setForm({ ...form, placa: e.target.value.toUpperCase() })} /></label>
          <label className="span2">Produto predominante<input value={form.produto_predominante} onChange={e => setForm({ ...form, produto_predominante: e.target.value })} /></label>
          <label>Valor da carga<input type="number" value={form.valor_carga} onChange={e => setForm({ ...form, valor_carga: e.target.value })} /></label>
          <label>Peso (kg)<input type="number" value={form.peso_kg} onChange={e => setForm({ ...form, peso_kg: e.target.value })} /></label>
          <label className="span4">Chaves das NF-e transportadas (uma por linha)<textarea rows={3} value={form.documentos.map((d: any) => d.chave).join('\n')} onChange={e => setForm({ ...form, documentos: e.target.value.split('\n').map(c => ({ chave: c.trim() })) })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/fiscal/cte', { body: {
          ...form, remetente_id: Number(form.remetente_id), destinatario_id: Number(form.destinatario_id), valor_prestacao: n(form.valor_prestacao), valor_receber: n(form.valor_receber),
          aliquota_icms: n(form.aliquota_icms), valor_carga: n(form.valor_carga), peso_kg: n(form.peso_kg), placa: form.placa || null,
          componentes: [{ nome: 'FRETE', valor: n(form.valor_prestacao) }], documentos: form.documentos.filter((d: any) => d.chave) } }), setErro, () => { setForm(null); lista.recarregar() })}>Emitir</button></div>
      </Modal>}
    </>
  )
}

// ---- MDF-e ----------------------------------------------------------------------------------------

export function MDFe() {
  const lista = useLista('/fiscal/mdfe')
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const vazio = { tipo_emitente: 2, uf_inicio: '', uf_fim: '', percurso: '', carregamento: { codigo_ibge: '', nome: '' }, descarga: { codigo_ibge: '', nome: '', nfe: '' },
    placa: '', tara_kg: '', uf_veiculo: '', condutor: { nome: '', cpf: '' }, rntrc: '', valor_carga: '', peso_kg: '' }
  return (
    <>
      <div className="topo"><h1>MDF-e</h1><button className="primario" onClick={() => setForm({ ...vazio })}>Novo MDF-e</button></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Só um MDF-e aberto por veículo no mesmo trajeto: encerre ao fim da viagem.</p>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Trajeto</th><th>Placa</th><th className="num">Carga</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.itens.map((m: any) => <tr key={m.id}><td>{m.numero}</td><td>{m.uf_inicio} → {m.uf_fim}</td><td>{m.placa}</td><td className="num">{brl(m.valor_carga)}</td><td><Est e={m.estado} /></td>
          <td className="acoes"><Acoes base="/fiscal/mdfe" id={m.id} setErro={setErro} />
            {['RASCUNHO', 'REJEITADO'].includes(m.estado) && <button className="pequeno primario" onClick={() => tentar(() => api(`/fiscal/mdfe/${m.id}/emitir`, { method: 'POST' }), setErro, lista.recarregar)}>Emitir</button>}
            {m.estado === 'AUTORIZADO' && <>
              <button className="pequeno" onClick={async () => { const mun = await pedirTexto('Município de encerramento (código IBGE):', m.descarregamento[0]?.codigo_ibge); if (mun) tentar(() => api(`/fiscal/mdfe/${m.id}/encerrar`, { body: { data: hoje(), municipio: mun } }), setErro, lista.recarregar) }}>Encerrar</button>
              <button className="pequeno" onClick={async () => { const j = await pedirJust(); if (j) tentar(() => api(`/fiscal/mdfe/${m.id}/cancelar`, { body: { justificativa: j } }), setErro, lista.recarregar) }}>Cancelar</button></>}</td></tr>)}</tbody></table>
        {lista.itens.length === 0 && <div className="vazio">Nenhum MDF-e.</div>}</div>
      {form && <Modal titulo="Novo MDF-e (rodoviário)" onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Emitente<select value={form.tipo_emitente} onChange={e => setForm({ ...form, tipo_emitente: Number(e.target.value) })}><option value={2}>Carga própria</option><option value={1}>Prestador de transporte</option></select></label>
          <label>UF carregamento<input value={form.uf_inicio} maxLength={2} onChange={e => setForm({ ...form, uf_inicio: e.target.value.toUpperCase() })} /></label>
          <label>UF descarregamento<input value={form.uf_fim} maxLength={2} onChange={e => setForm({ ...form, uf_fim: e.target.value.toUpperCase() })} /></label>
          <label>Percurso (UFs separadas por vírgula)<input value={form.percurso} onChange={e => setForm({ ...form, percurso: e.target.value.toUpperCase() })} /></label>
          <label>Município carregamento (IBGE)<input value={form.carregamento.codigo_ibge} onChange={e => setForm({ ...form, carregamento: { ...form.carregamento, codigo_ibge: e.target.value } })} /></label>
          <label>Nome<input value={form.carregamento.nome} onChange={e => setForm({ ...form, carregamento: { ...form.carregamento, nome: e.target.value } })} /></label>
          <label>Município descarga (IBGE)<input value={form.descarga.codigo_ibge} onChange={e => setForm({ ...form, descarga: { ...form.descarga, codigo_ibge: e.target.value } })} /></label>
          <label>Nome<input value={form.descarga.nome} onChange={e => setForm({ ...form, descarga: { ...form.descarga, nome: e.target.value } })} /></label>
          <label className="span4">Chaves NF-e (uma por linha)<textarea rows={3} value={form.descarga.nfe} onChange={e => setForm({ ...form, descarga: { ...form.descarga, nfe: e.target.value } })} /></label>
          <label>Placa<input value={form.placa} maxLength={7} onChange={e => setForm({ ...form, placa: e.target.value.toUpperCase() })} /></label>
          <label>Tara (kg)<input type="number" value={form.tara_kg} onChange={e => setForm({ ...form, tara_kg: e.target.value })} /></label>
          <label>UF do veículo<input value={form.uf_veiculo} maxLength={2} onChange={e => setForm({ ...form, uf_veiculo: e.target.value.toUpperCase() })} /></label>
          <label>RNTRC<input value={form.rntrc} maxLength={8} onChange={e => setForm({ ...form, rntrc: e.target.value })} /></label>
          <label className="span2">Condutor<input value={form.condutor.nome} onChange={e => setForm({ ...form, condutor: { ...form.condutor, nome: e.target.value } })} /></label>
          <label>CPF do condutor<input value={form.condutor.cpf} maxLength={11} onChange={e => setForm({ ...form, condutor: { ...form.condutor, cpf: e.target.value } })} /></label>
          <label>Valor da carga<input type="number" value={form.valor_carga} onChange={e => setForm({ ...form, valor_carga: e.target.value })} /></label>
          <label>Peso (kg)<input type="number" value={form.peso_kg} onChange={e => setForm({ ...form, peso_kg: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/fiscal/mdfe', { body: {
          tipo_emitente: form.tipo_emitente, uf_inicio: form.uf_inicio, uf_fim: form.uf_fim, percurso: form.percurso ? form.percurso.split(',').map((x: string) => x.trim()).filter(Boolean) : [],
          carregamento: [form.carregamento], descarregamento: [{ codigo_ibge: form.descarga.codigo_ibge, nome: form.descarga.nome, nfe: form.descarga.nfe.split('\n').map((x: string) => x.trim()).filter(Boolean) }],
          placa: form.placa, tara_kg: Number(form.tara_kg), uf_veiculo: form.uf_veiculo, condutores: [form.condutor], rntrc: form.rntrc || null,
          valor_carga: Number(form.valor_carga), peso_kg: Number(form.peso_kg) } }), setErro, () => { setForm(null); lista.recarregar() })}>Emitir</button></div>
      </Modal>}
    </>
  )
}

// ---- complementar, devoluções e remessas ----------------------------------------------------------

export function Complementares() {
  const lista = useLista('/fiscal/complementares')
  const nfes = useLista<any>('/fiscal/nfe').itens
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  return (
    <>
      <div className="topo"><h1>NF-e complementar</h1><button className="primario" onClick={() => setForm({ movimento_origem_id: '', tipo: 'PRECO', descricao: '', valor_produtos: '', bc_icms: '', valor_icms: '', valor_ipi: '', valor_icms_st: '', justificativa: '' })}>Nova complementar</button></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Complementa preço/quantidade ou imposto de uma NF-e autorizada (finNFe 2, com a chave referenciada). Usa a mesma numeração da NF-e,
        entra no livro e na apuração e, quando há valor a cobrar, gera o título.</p>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>Referência</th><th className="num">Total</th><th className="num">ICMS</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.itens.map((c: any) => <tr key={c.id}><td>{c.numero}</td><td>{c.tipo}</td><td style={{ fontSize: 11 }}>{c.chave_referenciada}</td><td className="num">{brl(c.valor_total)}</td><td className="num">{brl(c.valor_icms)}</td><td><Est e={c.estado} /></td>
          <td className="acoes"><Acoes base="/fiscal/complementares" id={c.id} setErro={setErro} /></td></tr>)}</tbody></table></div>
      {form && <Modal titulo="NF-e complementar" onFechar={() => setForm(null)}>
        <div className="form">
          <label className="span4">NF-e original (autorizada)<select value={form.movimento_origem_id} onChange={e => setForm({ ...form, movimento_origem_id: Number(e.target.value) })}><option value="">—</option>
            {nfes.filter(n => n.status_nfe === 'AUTORIZADA').map(n => <option key={n.id} value={n.id}>{n.numero} · {n.parceiro_nome ?? n.parceiro ?? ''} · {brl(n.valor_total)}</option>)}</select></label>
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}><option value="PRECO">Preço</option><option value="ICMS">ICMS</option><option value="IPI">IPI</option><option value="ICMS_ST">ICMS-ST</option></select></label>
          <label className="span3">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          {form.tipo === 'PRECO' && <label>Valor complementar<input type="number" value={form.valor_produtos} onChange={e => setForm({ ...form, valor_produtos: e.target.value })} /></label>}
          {form.tipo === 'ICMS' && <><label>Base ICMS<input type="number" value={form.bc_icms} onChange={e => setForm({ ...form, bc_icms: e.target.value })} /></label>
            <label>Valor ICMS<input type="number" value={form.valor_icms} onChange={e => setForm({ ...form, valor_icms: e.target.value })} /></label></>}
          {form.tipo === 'IPI' && <label>Valor IPI<input type="number" value={form.valor_ipi} onChange={e => setForm({ ...form, valor_ipi: e.target.value })} /></label>}
          {form.tipo === 'ICMS_ST' && <label>Valor ICMS-ST<input type="number" value={form.valor_icms_st} onChange={e => setForm({ ...form, valor_icms_st: e.target.value })} /></label>}
          <label className="span4">Justificativa<input value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/fiscal/complementares', { body: {
          ...form, ...Object.fromEntries(['valor_produtos', 'bc_icms', 'valor_icms', 'valor_ipi', 'valor_icms_st'].map(k => [k, Number(form[k] || 0)])) } }), setErro, () => { setForm(null); lista.recarregar() })}>Emitir</button></div>
      </Modal>}
    </>
  )
}

export function Devolucoes() {
  const [chave, setChave] = useState('')
  const [doc, setDoc] = useState<any | null>(null)
  const [qtds, setQtds] = useState<Record<number, string>>({})
  const [motivo, setMotivo] = useState('')
  const [previa, setPrevia] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const itens = () => Object.entries(qtds).filter(([, v]) => Number(v) > 0).map(([k, v]) => ({ item_id: Number(k), quantidade: Number(v) }))
  return (
    <>
      <div className="topo"><h1>Devoluções fiscais</h1></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">Pela chave da NF-e de origem: escolha itens e quantidades, confira os tributos proporcionais e o CFOP de devolução e informe o motivo. A devolução
        movimenta estoque, financeiro e contábil e emite a NF-e própria referenciando a original.</p>
      <div className="filtros"><label className="campo">Chave da NF-e<input value={chave} onChange={e => setChave(e.target.value.replace(/\D/g, ''))} style={{ width: 360 }} /></label>
        <button onClick={() => tentar(async () => { setDoc(await api(`/fiscal/devolucoes/documento?chave=${chave}`)); setQtds({}); setPrevia(null) }, setErro)}>Buscar</button></div>
      {doc && <>
        <p>NF-e {doc.documento.numero} · {doc.documento.parceiro}</p>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Saldo</th><th>CFOP</th><th className="num">Devolver</th></tr></thead>
          <tbody>{doc.itens.map((i: any) => <tr key={i.item_id}><td>{i.produto}</td><td className="num">{Number(i.saldo)}</td><td>{i.cfop_origem} → {i.cfop_devolucao ?? 'do tipo de devolução'}</td>
            <td className="num"><input type="number" value={qtds[i.item_id] ?? ''} max={Number(i.saldo)} onChange={e => setQtds({ ...qtds, [i.item_id]: e.target.value })} style={{ width: 90 }} /></td></tr>)}</tbody></table></div>
        <div className="form"><label className="span3">Motivo<input value={motivo} onChange={e => setMotivo(e.target.value)} /></label></div>
        {previa && <p>Valor {brl(previa.totais.valor_total)} · ICMS {brl(previa.totais.valor_icms)} · IPI {brl(previa.totais.valor_ipi)} · PIS {brl(previa.totais.valor_pis)} · COFINS {brl(previa.totais.valor_cofins)}</p>}
        <div className="botoes">
          <button onClick={() => tentar(async () => setPrevia(await api('/fiscal/devolucoes/previa', { body: { movimento_origem_id: doc.documento.id, itens: itens(), motivo: motivo || 'prévia da devolução' } })), setErro)}>Conferir tributos</button>
          <button className="primario" onClick={() => tentar(async () => { const r: any = await api('/fiscal/devolucoes', { body: { movimento_origem_id: doc.documento.id, itens: itens(), motivo } }); setMsg(`Devolução ${r.numero ?? ''} gerada (${r.status_nfe ?? 'sem NF-e'}). Transmita a NF-e em Fiscal → NF-e.`); setDoc(null) }, setErro)}>Gerar devolução</button></div>
      </>}
    </>
  )
}

export function Remessas() {
  const lista = useLista('/fiscal/remessas')
  const [erro, setErro] = useState('')
  return (
    <>
      <div className="topo"><h1>Remessas e retornos</h1><button onClick={() => tentar(() => api('/fiscal/remessas/sincronizar', { method: 'POST' }), setErro, lista.recarregar)}>Atualizar</button></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
      <p className="muted">Mercadoria em poder de terceiros, identificada pelo CFOP (conserto 5915, demonstração 5912, industrialização 5901, consignação 5917, armazém 5905,
        comodato 5908) e baixada pelos retornos do mesmo parceiro (1916, 1913, 1902/1903, 1918/1919, 1906, 1909). Prazo padrão: conserto e industrialização 180 dias, demonstração 60.</p>
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>Parceiro</th><th>Remessa</th><th>Prazo</th><th>Itens (saldo)</th><th className="num">Saldo</th><th>Situação</th></tr></thead>
        <tbody>{lista.itens.map((c: any) => <tr key={c.id} className={c.vencida ? 'alerta' : ''}><td>{c.tipo}</td><td>{c.parceiro}</td><td>{dataBR(c.data)}</td>
          <td>{c.prazo ? `${dataBR(c.prazo)}${c.dias_para_vencer != null ? ` (${c.dias_para_vencer} dias)` : ''}` : '—'}</td>
          <td>{c.itens.map((i: any, n: number) => <div key={n}>{i.produto}: {Number(i.saldo)} de {Number(i.quantidade)}</div>)}</td>
          <td className="num">{brl(c.saldo_valor)}</td><td><Est e={c.estado} />{c.vencida && ' vencida'}</td></tr>)}</tbody></table>
        {lista.itens.length === 0 && <div className="vazio">Nenhuma remessa em aberto.</div>}</div>
    </>
  )
}
