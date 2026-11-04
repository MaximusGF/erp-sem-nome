// Logística e transportes (Atlas ERP-0080 a ERP-0091)
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import Modal from '../components/Modal'
import { confirmar as confirmarDialogo, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'
import { useUfDaEmpresa } from '../empresa'

const B = '/logistica'
async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const confirmar = async (texto: string) => await confirmarDialogo(texto)
const dataHora = (s?: string | null) => (s ? `${dataBR(s)} ${s.slice(11, 16)}` : '—')
const nulo = (v: any) => (v === '' || v === undefined ? null : v)
const VERDE = ['CONTRATADA', 'ENTREGUE', 'EXPEDIDO', 'CONFERIDO', 'APROVADO', 'PROGRAMADO', 'PROGRAMADA', 'RESOLVIDA', 'LIBERADO', 'RECEBIDO', 'CONCLUIDA', 'FECHADA']
const VERMELHO = ['CANCELADA', 'CANCELADO', 'RECUSADA']
const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${VERDE.includes(s) ? 'FATURADO' : VERMELHO.includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
const MODAIS = ['RODOVIARIO', 'AEREO', 'MARITIMO', 'FERROVIARIO', 'CABOTAGEM']
const Kpi = ({ rotulo, valor, alerta }: { rotulo: string; valor: any; alerta?: boolean }) =>
  <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{rotulo}</div><div className="valor">{valor}</div></div>
const pct = (v: number | null | undefined) => (v == null ? '—' : `${num(v, 1)}%`)

function useAux(quais: string[]) {
  const [aux, setAux] = useState<Record<string, any[]>>({})
  useEffect(() => {
    const urls: Record<string, string> = {
      transportadoras: '/cadastros/parceiros?eh_fornecedor=true', fornecedores: '/cadastros/parceiros?eh_fornecedor=true',
      pedidos: '/movimentos?classe=VENDA&limit=300', compras: '/movimentos?classe=COMPRA&limit=300',
      produtos: '/cadastros/produtos', centros: '/contabil/centros-custo', naturezas: '/cadastros/naturezas?ativo=true',
      ordens: `${B}/ordens`, consolidacoes: `${B}/consolidacoes`,
    }
    quais.forEach(k => api<any[]>(urls[k]).then(v => setAux(a => ({ ...a, [k]: v }))).catch(() => undefined))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return (k: string) => aux[k] ?? []
}
const Sel = ({ itens, value, onChange, vazio, rotulo }: { itens: any[]; value: any; onChange: (v: number | null) => void; vazio: string; rotulo?: (i: any) => string }) => (
  <select value={value ?? ''} onChange={e => onChange(e.target.value ? Number(e.target.value) : null)}>
    <option value="">{vazio}</option>
    {itens.map(i => <option key={i.id} value={i.id}>{rotulo ? rotulo(i) : i.codigo ? `${i.codigo} ${i.descricao ?? i.nome}` : i.nome ?? i.descricao}</option>)}
  </select>
)
const pedidoRotulo = (m: any) => `${m.tipo_codigo} nº ${m.numero ?? m.id} — ${m.parceiro_nome ?? ''} (${dataBR(m.data_emissao)})`
const ordemRotulo = (o: any) => `OT ${o.numero} — ${o.transportadora} (${o.estado})`

function arquivoParaDataUrl(f: File): Promise<string> {
  return new Promise((ok, falha) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = falha; r.readAsDataURL(f) })
}
const Arquivo = ({ onChange }: { onChange: (v: string | null) => void }) =>
  <input type="file" accept="image/*,application/pdf" onChange={async e => { const f = e.target.files?.[0]; onChange(f ? await arquivoParaDataUrl(f) : null) }} />

/** Assinatura desenhada com o dedo/mouse; devolve a imagem em data URL. */
function Assinatura({ onChange }: { onChange: (v: string | null) => void }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const desenhando = useRef(false)
  const ponto = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    return [e.clientX - r.left, e.clientY - r.top]
  }
  return (
    <div>
      <canvas ref={ref} width={360} height={110} style={{ border: '1px solid var(--border)', borderRadius: 4, touchAction: 'none', background: '#fff', maxWidth: '100%' }}
        onPointerDown={e => { desenhando.current = true; const c = e.currentTarget.getContext('2d')!; const [x, y] = ponto(e); c.beginPath(); c.moveTo(x, y) }}
        onPointerMove={e => { if (!desenhando.current) return; const c = e.currentTarget.getContext('2d')!; const [x, y] = ponto(e); c.lineTo(x, y); c.stroke() }}
        onPointerUp={() => { desenhando.current = false; onChange(ref.current?.toDataURL('image/png') ?? null) }} />
      <div><button type="button" className="pequeno" onClick={() => { const c = ref.current; c?.getContext('2d')?.clearRect(0, 0, c.width, c.height); onChange(null) }}>Limpar assinatura</button></div>
    </div>
  )
}

// ---- Painel logístico (ERP-0080) --------------------------------------------------------------------

export function PainelLogistico() {
  const aux = useAux(['transportadoras'])
  const [filtro, setFiltro] = useState({ modal: '', transportadora_id: '' })
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    const p = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))
    api(`${B}/painel?${p}`).then(setD).catch(e => setErro(e.message))
  }, [filtro])
  return (
    <>
      <div className="topo"><h1>Painel logístico</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <select value={filtro.modal} onChange={e => setFiltro({ ...filtro, modal: e.target.value })}><option value="">Todos os modais</option>{MODAIS.map(m => <option key={m}>{m}</option>)}</select>
        <Sel itens={aux('transportadoras')} value={filtro.transportadora_id || null} vazio="Todas as transportadoras" onChange={v => setFiltro({ ...filtro, transportadora_id: v ? String(v) : '' })} />
      </div>
      {d && <>
        <div className="cards">
          <Kpi rotulo="Entregas programadas" valor={d.entregas_programadas} />
          <Kpi rotulo="Entregas atrasadas" valor={d.entregas_atrasadas} alerta={d.entregas_atrasadas > 0} />
          <Kpi rotulo="Containers em trânsito" valor={d.containers_em_transito} />
          <Kpi rotulo="OTIF do mês" valor={pct(d.otif)} />
          <Kpi rotulo="Ocorrências abertas" valor={d.ocorrencias_abertas} alerta={d.ocorrencias_abertas > 0} />
          <Kpi rotulo="Custo de frete do mês" valor={brl(d.custo_frete_total)} />
        </div>
        <h3>KPIs</h3>
        <div className="tabela"><table>
          <thead><tr><th>Métrica</th><th>Período</th><th className="num">Resultado</th></tr></thead>
          <tbody>{d.kpis.map((k: any) => <tr key={k.metrica}><td>{k.metrica}</td><td>{k.periodo}</td><td className="num">{k.resultado ?? '—'}</td></tr>)}</tbody>
        </table></div>
        <h3>Entregas atrasadas</h3>
        <div className="tabela"><table>
          <thead><tr><th>Documento</th><th>Destino</th><th>Previsão</th><th className="num">Dias de atraso</th></tr></thead>
          <tbody>{d.atrasadas.map((a: any) => <tr key={a.parada_id} className="alerta"><td>{a.documento}</td><td>{a.cidade}/{a.uf}</td><td>{dataBR(a.previsao)}</td><td className="num">{a.dias_atraso}</td></tr>)}</tbody>
        </table>{d.atrasadas.length === 0 && <div className="vazio">Nenhuma entrega atrasada.</div>}</div>
      </>}
    </>
  )
}

// ---- Contratação de frete e tabelas (ERP-0081) ----------------------------------------------------------

export function ContratacaoFrete() {
  const aux = useAux(['transportadoras', 'pedidos'])
  const ufEmpresa = useUfDaEmpresa()  // origem sugerida = UF da filial (antes SP fixo)
  const [aba, setAba] = useState<'contratacoes' | 'tabelas'>('contratacoes')
  const [estado, setEstado] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [tabelas, setTabelas] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [tab, setTab] = useState<any | null>(null)
  const [manual, setManual] = useState<any | null>(null)
  const [sim, setSim] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/contratacoes${estado ? `?estado=${estado}` : ''}`).then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message))
    api<any[]>(`${B}/tabelas-frete`).then(setTabelas).catch(e => setErro(e.message))
  }, [estado])
  useEffect(carregar, [carregar])
  const novo = { pedido_id: null, referencia_pedido: '', origem: '', destino: '', uf_origem: ufEmpresa, uf_destino: '', distancia_km: 0, modal: 'RODOVIARIO', tipo_carga: 'FRACIONADA', peso_estimado: '', volume_estimado: 0, valor_mercadoria: 0, seguro: false, apolice_seguro: '', data_coleta: hoje() }
  const salvar = () => tentar(() => api(form.id ? `${B}/contratacoes/${form.id}` : `${B}/contratacoes`, {
    method: form.id ? 'PUT' : 'POST', body: { ...form, referencia_pedido: nulo(form.referencia_pedido), apolice_seguro: nulo(form.apolice_seguro), peso_estimado: Number(form.peso_estimado) },
  }), setErro, () => { setForm(null); carregar() })
  const salvarTabela = () => tentar(() => api(tab.id ? `${B}/tabelas-frete/${tab.id}` : `${B}/tabelas-frete`, {
    method: tab.id ? 'PUT' : 'POST', body: { ...tab, uf_origem: nulo(tab.uf_origem), uf_destino: nulo(tab.uf_destino), vigencia_fim: nulo(tab.vigencia_fim),
      faixas: tab.faixas.filter((f: any) => f.peso_ate !== '').map((f: any) => ({ peso_ate: Number(f.peso_ate), valor: Number(f.valor) })) },
  }), setErro, () => { setTab(null); carregar() })
  const acao = async (caminho: string, body?: any, msg?: string) => {
    if (msg && !(await confirmar(msg))) return
    tentar(() => api(`${B}/contratacoes/${sel.id}/${caminho}`, { method: 'POST', body }), setErro, carregar)
  }
  const gerarOrdem = async () => (await confirmar('Gerar ordem de transporte desta contratação?')) &&
    tentar(() => api(`${B}/ordens`, { body: { contratacao_id: sel.id } }), setErro, () => { window.location.href = '/logistica/ordens' })
  const f = form, set = (k: string, v: any) => setForm({ ...form, [k]: v })
  return (
    <>
      <div className="topo"><h1>Contratação de frete</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          {aba === 'contratacoes' ? <button className="primario" onClick={() => setForm(novo)}>Nova contratação</button>
            : <button className="primario" onClick={() => setTab({ transportadora_id: null, descricao: '', modal: 'RODOVIARIO', uf_origem: '', uf_destino: '', vigencia_inicio: hoje(), vigencia_fim: '', prazo_dias: 1, frete_minimo: 0, ad_valorem_percentual: 0, gris_percentual: 0, pedagio_fracao_100kg: 0, valor_km: 0, excedente_kg: 0, fator_cubagem: 300, ativo: true, faixas: [{ peso_ate: '', valor: '' }] })}>Nova tabela</button>}
        </div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas">
        <button className={aba === 'contratacoes' ? 'ativa' : ''} onClick={() => setAba('contratacoes')}>Contratações</button>
        <button className={aba === 'tabelas' ? 'ativa' : ''} onClick={() => setAba('tabelas')}>Tabelas de frete</button>
      </div>
      {aba === 'contratacoes' && <>
        <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todas as situações</option>{['RASCUNHO', 'COTADA', 'CONTRATADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></div>
        <div className="tabela"><table>
          <thead><tr><th>Nº</th><th>Pedido/OC</th><th>Origem → destino</th><th>Modal</th><th className="num">Peso (kg)</th><th>Transportadora</th><th className="num">Frete</th><th>Previsão</th><th>Situação</th></tr></thead>
          <tbody>{lista.map(c => (
            <tr key={c.id} className={sel?.id === c.id ? 'selecionada' : 'clicavel'} onClick={() => setSel(c)}>
              <td>{c.numero}</td><td>{c.referencia_pedido ?? '—'}</td><td>{c.origem} ({c.uf_origem}) → {c.destino} ({c.uf_destino})</td><td>{c.modal}</td>
              <td className="num">{num(c.peso_estimado)}</td><td>{c.transportadora ?? '—'}</td><td className="num">{brl(c.valor_frete)}</td><td>{dataBR(c.data_prevista)}</td><td><Situacao s={c.estado} /></td></tr>
          ))}</tbody>
        </table>{lista.length === 0 && <div className="vazio">Nenhuma contratação.</div>}</div>
        {sel && <div className="card">
          <h3>Contratação {sel.numero} — cotações</h3>
          <div className="botoes">
            {['RASCUNHO', 'COTADA'].includes(sel.estado) && <>
              <button onClick={() => setForm({ ...sel, referencia_pedido: sel.referencia_pedido ?? '', apolice_seguro: sel.apolice_seguro ?? '' })}>Alterar</button>
              <button className="primario" onClick={() => acao('cotar')}>Cotar pelas tabelas</button>
              <button onClick={() => setManual({ transportadora_id: null, modal: sel.modal, preco: '', prazo_dias: 1, observacao: '' })}>Cotação manual</button></>}
            {sel.estado === 'CONTRATADA' && <button className="primario" onClick={gerarOrdem}>Gerar ordem de transporte</button>}
            {sel.estado !== 'CANCELADA' && <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          </div>
          <div className="tabela"><table>
            <thead><tr><th>Transportadora</th><th>Origem</th><th>Modal</th><th className="num">Preço</th><th className="num">Prazo (dias úteis)</th><th>Componentes</th><th></th></tr></thead>
            <tbody>{sel.cotacoes.map((x: any) => (
              <tr key={x.id} className={x.escolhida ? 'selecionada' : ''}><td>{x.transportadora}</td><td>{x.origem}</td><td>{x.modal}</td><td className="num">{brl(x.preco)}</td><td className="num">{x.prazo_dias}</td>
                <td className="muted">{x.componentes.map((c: any) => `${c.nome} ${brl(c.valor)}`).join(' · ') || x.observacao}</td>
                <td>{sel.estado === 'COTADA' && <button className="pequeno primario" onClick={async () => {
                  const menor = Math.min(...sel.cotacoes.map((c: any) => c.preco))
                  const just = x.preco > menor ? await pedirTexto('Não é a de menor preço: justifique a escolha') : ''
                  if (just !== null) acao('contratar', { cotacao_id: x.id, justificativa: just || null })
                }}>Contratar</button>}{x.escolhida && 'Escolhida'}</td></tr>
            ))}</tbody>
          </table>{sel.cotacoes.length === 0 && <div className="vazio">Sem cotações: cote pelas tabelas vigentes ou informe uma cotação manual.</div>}</div>
        </div>}
      </>}
      {aba === 'tabelas' && <div className="tabela"><table>
        <thead><tr><th>Descrição</th><th>Transportadora</th><th>Modal</th><th>Rota</th><th>Vigência</th><th className="num">Prazo</th><th className="num">Mínimo</th><th>Faixas</th><th></th></tr></thead>
        <tbody>{tabelas.map(t => (
          <tr key={t.id}><td>{t.descricao}</td><td>{t.transportadora}</td><td>{t.modal}</td><td>{t.uf_origem || '*'} → {t.uf_destino || '*'}</td>
            <td>{dataBR(t.vigencia_inicio)} a {t.vigencia_fim ? dataBR(t.vigencia_fim) : 'indeterminado'}</td><td className="num">{t.prazo_dias}</td><td className="num">{brl(t.frete_minimo)}</td>
            <td className="muted">{t.faixas.map((x: any) => `até ${num(x.peso_ate, 0)} kg ${brl(x.valor)}`).join(' · ')}</td>
            <td className="acoes"><button className="pequeno" onClick={() => setTab({ ...t, uf_origem: t.uf_origem ?? '', uf_destino: t.uf_destino ?? '', vigencia_fim: t.vigencia_fim ?? '' })}>Alterar</button>
              <button className="pequeno" onClick={() => setSim({ tabela: t, peso: 100, volume_m3: 0, valor_mercadoria: 0, distancia_km: 0, resultado: null })}>Simular</button></td></tr>
        ))}</tbody>
      </table>{tabelas.length === 0 && <div className="vazio">Nenhuma tabela de frete.</div>}</div>}

      {f && <Modal titulo={f.id ? `Contratação ${f.numero}` : 'Nova contratação de frete'} onFechar={() => setForm(null)} largo>
        <h3>Identificação e operação</h3>
        <div className="form">
          <label className="span2">Pedido de origem<Sel itens={aux('pedidos')} value={f.pedido_id} vazio="Sem pedido do ERP" rotulo={pedidoRotulo} onChange={v => set('pedido_id', v)} /></label>
          <label className="span2">Pedido/OC (referência)<input value={f.referencia_pedido} onChange={e => set('referencia_pedido', e.target.value)} /></label>
          <label className="span2">Origem<input value={f.origem} onChange={e => set('origem', e.target.value)} /></label>
          <label>UF origem<input maxLength={2} value={f.uf_origem} onChange={e => set('uf_origem', e.target.value.toUpperCase())} /></label>
          <label>Data de coleta<input type="date" value={f.data_coleta} onChange={e => set('data_coleta', e.target.value)} /></label>
          <label className="span2">Destino<input value={f.destino} onChange={e => set('destino', e.target.value)} /></label>
          <label>UF destino<input maxLength={2} value={f.uf_destino} onChange={e => set('uf_destino', e.target.value.toUpperCase())} /></label>
          <label>Distância (km)<input type="number" value={f.distancia_km} onChange={e => set('distancia_km', Number(e.target.value))} /></label>
          <label>Modal<select value={f.modal} onChange={e => set('modal', e.target.value)}>{MODAIS.map(m => <option key={m}>{m}</option>)}</select></label>
          <label>Tipo de carga<select value={f.tipo_carga} onChange={e => set('tipo_carga', e.target.value)}>{['FRACIONADA', 'LOTACAO', 'PERIGOSA', 'REFRIGERADA', 'GRANEL'].map(m => <option key={m}>{m}</option>)}</select></label>
          <label>Peso estimado (kg)<input type="number" value={f.peso_estimado} onChange={e => set('peso_estimado', e.target.value)} /></label>
          <label>Volume estimado (m³)<input type="number" step="0.01" value={f.volume_estimado} onChange={e => set('volume_estimado', Number(e.target.value))} /></label>
          <label className="check"><input type="checkbox" checked={f.seguro} onChange={e => set('seguro', e.target.checked)} />Seguro</label>
          <label>Apólice<input value={f.apolice_seguro} onChange={e => set('apolice_seguro', e.target.value)} /></label>
        </div>
        <h3>Valores e cálculos</h3>
        <div className="form"><label>Valor da mercadoria<input type="number" step="0.01" value={f.valor_mercadoria} onChange={e => set('valor_mercadoria', Number(e.target.value))} /></label>
          {f.id && <label>Valor do frete<input disabled value={brl(f.valor_frete)} /></label>}</div>
        <p className="muted">Fracionada ou aérea exige volume (cubagem). Carga perigosa ou acima de R$ 50.000,00 exige seguro com apólice.</p>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}

      {manual && <Modal titulo="Cotação manual" onFechar={() => setManual(null)}>
        <div className="form">
          <label className="span2">Transportadora<Sel itens={aux('transportadoras')} value={manual.transportadora_id} vazio="Selecione…" onChange={v => setManual({ ...manual, transportadora_id: v })} /></label>
          <label>Modal<select value={manual.modal} onChange={e => setManual({ ...manual, modal: e.target.value })}>{MODAIS.map(m => <option key={m}>{m}</option>)}</select></label>
          <label>Preço<input type="number" step="0.01" value={manual.preco} onChange={e => setManual({ ...manual, preco: e.target.value })} /></label>
          <label>Prazo (dias úteis)<input type="number" value={manual.prazo_dias} onChange={e => setManual({ ...manual, prazo_dias: Number(e.target.value) })} /></label>
          <label className="span3">Observação<input value={manual.observacao} onChange={e => setManual({ ...manual, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/contratacoes/${sel.id}/cotacoes`, { body: { ...manual, preco: Number(manual.preco), observacao: nulo(manual.observacao) } }), setErro, () => { setManual(null); carregar() })}>Incluir</button></div>
      </Modal>}

      {tab && <Modal titulo={tab.id ? 'Tabela de frete' : 'Nova tabela de frete'} onFechar={() => setTab(null)} largo>
        <div className="form">
          <label className="span2">Descrição<input value={tab.descricao} onChange={e => setTab({ ...tab, descricao: e.target.value })} /></label>
          <label className="span2">Transportadora<Sel itens={aux('transportadoras')} value={tab.transportadora_id} vazio="Selecione…" onChange={v => setTab({ ...tab, transportadora_id: v })} /></label>
          <label>Modal<select value={tab.modal} onChange={e => setTab({ ...tab, modal: e.target.value })}>{MODAIS.map(m => <option key={m}>{m}</option>)}</select></label>
          <label>UF origem (vazio = todas)<input maxLength={2} value={tab.uf_origem} onChange={e => setTab({ ...tab, uf_origem: e.target.value.toUpperCase() })} /></label>
          <label>UF destino<input maxLength={2} value={tab.uf_destino} onChange={e => setTab({ ...tab, uf_destino: e.target.value.toUpperCase() })} /></label>
          <label>Prazo (dias úteis)<input type="number" value={tab.prazo_dias} onChange={e => setTab({ ...tab, prazo_dias: Number(e.target.value) })} /></label>
          <label>Vigência início<input type="date" value={tab.vigencia_inicio} onChange={e => setTab({ ...tab, vigencia_inicio: e.target.value })} /></label>
          <label>Vigência fim<input type="date" value={tab.vigencia_fim} onChange={e => setTab({ ...tab, vigencia_fim: e.target.value })} /></label>
          {([['frete_minimo', 'Frete mínimo'], ['ad_valorem_percentual', 'Ad valorem (%)'], ['gris_percentual', 'GRIS (%)'], ['pedagio_fracao_100kg', 'Pedágio por 100 kg'],
            ['valor_km', 'Valor por km'], ['excedente_kg', 'Excedente por kg'], ['fator_cubagem', 'Cubagem (kg/m³)']] as const).map(([k, r]) =>
            <label key={k}>{r}<input type="number" step="0.0001" value={tab[k]} onChange={e => setTab({ ...tab, [k]: Number(e.target.value) })} /></label>)}
          <label className="check"><input type="checkbox" checked={tab.ativo} onChange={e => setTab({ ...tab, ativo: e.target.checked })} />Ativa</label>
        </div>
        <h3>Faixas de peso</h3>
        <div className="tabela"><table>
          <thead><tr><th>Peso até (kg)</th><th>Valor</th><th></th></tr></thead>
          <tbody>{tab.faixas.map((x: any, i: number) => {
            const sf = (k: string, v: any) => setTab({ ...tab, faixas: tab.faixas.map((y: any, j: number) => j === i ? { ...y, [k]: v } : y) })
            return <tr key={i}><td><input type="number" value={x.peso_ate} onChange={e => sf('peso_ate', e.target.value)} /></td>
              <td><input type="number" step="0.01" value={x.valor} onChange={e => sf('valor', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setTab({ ...tab, faixas: tab.faixas.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setTab({ ...tab, faixas: [...tab.faixas, { peso_ate: '', valor: '' }] })}>Nova faixa</button><button className="primario" onClick={salvarTabela}>Salvar</button></div>
      </Modal>}

      {sim && <Modal titulo={`Simular — ${sim.tabela.descricao}`} onFechar={() => setSim(null)}>
        <div className="form">
          {(['peso', 'volume_m3', 'valor_mercadoria', 'distancia_km'] as const).map(k =>
            <label key={k}>{{ peso: 'Peso (kg)', volume_m3: 'Volume (m³)', valor_mercadoria: 'Valor da mercadoria', distancia_km: 'Distância (km)' }[k]}
              <input type="number" value={sim[k]} onChange={e => setSim({ ...sim, [k]: Number(e.target.value) })} /></label>)}
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
          const r = await api(`${B}/tabelas-frete/${sim.tabela.id}/simular`, { body: sim }); setSim({ ...sim, resultado: r })
        }, setErro)}>Calcular</button></div>
        {sim.resultado && <div className="tabela"><table><tbody>
          <tr><td>Peso taxado</td><td className="num">{num(sim.resultado.peso_taxado)} kg (cubado {num(sim.resultado.peso_cubado)})</td></tr>
          {sim.resultado.componentes.map((c: any) => <tr key={c.nome}><td>{c.nome}</td><td className="num">{brl(c.valor)}</td></tr>)}
          <tr><th>Total</th><th className="num">{brl(sim.resultado.total)}</th></tr></tbody></table></div>}
      </Modal>}
    </>
  )
}

// ---- Ordens de transporte (ERP-0082) --------------------------------------------------------------------

function FormVeiculo({ v, setV, aux }: { v: any; setV: (x: any) => void; aux: (k: string) => any[] }) {
  return (
    <div className="form">
      <label className="span2">Transportadora<Sel itens={aux('transportadoras')} value={v.transportadora_id} vazio="Frota própria" onChange={x => setV({ ...v, transportadora_id: x })} /></label>
      <label>Placa<input maxLength={7} value={v.veiculo_placa ?? ''} onChange={e => setV({ ...v, veiculo_placa: e.target.value.toUpperCase() })} /></label>
      <label>Capacidade (kg)<input type="number" value={v.capacidade_kg ?? 0} onChange={e => setV({ ...v, capacidade_kg: Number(e.target.value) })} /></label>
      <label className="span2">Motorista<input value={v.motorista_nome ?? ''} onChange={e => setV({ ...v, motorista_nome: e.target.value })} /></label>
      <label>CPF do motorista<input maxLength={11} value={v.motorista_cpf ?? ''} onChange={e => setV({ ...v, motorista_cpf: e.target.value.replace(/\D/g, '') })} /></label>
    </div>
  )
}
const corpoVeiculo = (v: any) => ({ ...v, veiculo_placa: nulo(v.veiculo_placa), motorista_nome: nulo(v.motorista_nome), motorista_cpf: nulo(v.motorista_cpf) })

export function OrdensTransporte() {
  const aux = useAux(['transportadoras', 'pedidos'])
  const [estado, setEstado] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [doc, setDoc] = useState<any | null>(null)
  const [fiscais, setFiscais] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/ordens${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [estado])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/ordens/${id}`).then(setSel).catch(e => setErro(e.message))
  const recarregar = () => { carregar(); if (sel) abrir(sel.id) }
  const post = async (caminho: string, body?: any, msg?: string) => {
    if (msg && !(await confirmar(msg))) return
    tentar(() => api(`${B}/ordens/${sel.id}/${caminho}`, { method: 'POST', body }), setErro, recarregar)
  }
  const carregarSaldo = (movimento_id: number | null) => {
    if (!movimento_id) { setDoc({ ...doc, movimento_id: null, itens: [] }); return }
    api(`${B}/saldo-entrega/${movimento_id}`).then((s: any) => setDoc({ ...doc, movimento_id, itens: s.itens.map((i: any) => ({ ...i, quantidade: i.saldo })) })).catch(e => setErro(e.message))
  }
  const mover = (i: number, d: number) => {
    const ids = sel.paradas.map((p: any) => p.id)
    const j = i + d
    if (j < 0 || j >= ids.length) return
    ;[ids[i], ids[j]] = [ids[j], ids[i]]
    tentar(() => api(`${B}/ordens/${sel.id}/sequencia`, { method: 'PUT', body: { paradas: ids } }).then(setSel), setErro)
  }
  return (
    <>
      <div className="topo"><h1>Ordens de transporte</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ transportadora_id: null, modal: 'RODOVIARIO', veiculo_placa: '', capacidade_kg: 0, motorista_nome: '', motorista_cpf: '', origem: '', rota_prevista: '', entrega_prevista: hoje(1), valor_frete_previsto: 0 })}>Nova ordem</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todas as situações</option>{['ABERTA', 'EM_TRANSITO', 'ENTREGUE', 'ENTREGUE_PARCIAL', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></div>
      <div className="tabela"><table>
        <thead><tr><th>OT</th><th>Rastreio</th><th>Transportadora</th><th>Veículo</th><th>Motorista</th><th className="num">Entregas</th><th className="num">Peso (kg)</th><th>Entrega prevista</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => (
          <tr key={o.id} className={sel?.id === o.id ? 'selecionada' : 'clicavel'} onClick={() => abrir(o.id)}>
            <td>{o.numero}</td><td>{o.codigo_rastreio}</td><td>{o.transportadora}</td><td>{o.veiculo_placa ?? '—'}</td><td>{o.motorista_nome ?? '—'}</td>
            <td className="num">{o.entregues}/{o.entregas}</td><td className="num">{num(o.peso_total)}</td><td>{dataBR(o.entrega_prevista)}</td><td><Situacao s={o.estado} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma ordem de transporte.</div>}</div>

      {sel && <div className="card">
        <h3>OT {sel.numero} · {sel.codigo_rastreio} <Situacao s={sel.estado} /></h3>
        <p className="muted">CT-e: {sel.chave_cte ?? '—'} · MDF-e: {sel.chave_mdfe ?? '—'} · Rota: {sel.rota_prevista ?? '—'} · Frete previsto {brl(sel.valor_frete_previsto)}</p>
        <div className="botoes">
          {sel.estado === 'ABERTA' && <>
            <button onClick={() => setForm({ ...sel })}>Alterar</button>
            <button onClick={() => setDoc({ movimento_id: null, janela_inicio: '', janela_fim: '', volumes: 1, latitude: '', longitude: '', itens: [] })}>Incluir NF/pedido</button>
            <button className="primario" onClick={() => post('despachar', undefined, 'Despachar a ordem (saída do veículo)?')}>Despachar</button>
            <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento'); if (m) post('cancelar', { motivo: m }) }}>Cancelar</button></>}
          {['ABERTA', 'EM_TRANSITO'].includes(sel.estado) && <button onClick={() => setFiscais({ chave_cte: sel.chave_cte ?? '', chave_mdfe: sel.chave_mdfe ?? '' })}>CT-e / MDF-e</button>}
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Seq.</th><th>Documento</th><th>Cliente</th><th>Destino</th><th>Janela</th><th>Previsão</th><th className="num">Peso</th><th className="num">Valor</th><th>Itens</th><th>Situação</th><th></th></tr></thead>
          <tbody>{sel.paradas.map((p: any, i: number) => (
            <tr key={p.id}><td>{p.sequencia}</td><td>{p.documento}</td><td>{p.cliente}</td><td>{p.cidade}/{p.uf}</td><td>{p.janela_inicio ? `${p.janela_inicio}–${p.janela_fim ?? ''}` : '—'}</td>
              <td>{dataBR(p.previsao)}</td><td className="num">{num(p.peso)}</td><td className="num">{brl(p.valor)}</td>
              <td className="muted">{p.itens.map((x: any) => `${x.descricao}: ${num(x.quantidade, 0)}${p.status !== 'PENDENTE' ? ` (aceito ${num(x.quantidade_aceita, 0)})` : ''}`).join('; ')}</td>
              <td><Situacao s={p.status} /></td>
              <td className="acoes">{sel.estado === 'ABERTA' && <>
                <button className="pequeno" onClick={() => mover(i, -1)}>↑</button><button className="pequeno" onClick={() => mover(i, 1)}>↓</button>
                <button className="pequeno perigo" onClick={async () => (await confirmar('Remover esta entrega da ordem?')) && tentar(() => api(`${B}/ordens/${sel.id}/paradas/${p.id}`, { method: 'DELETE' }), setErro, recarregar)}>Remover</button></>}</td></tr>
          ))}</tbody>
        </table>{sel.paradas.length === 0 && <div className="vazio">Inclua as notas ou pedidos a entregar.</div>}</div>
      </div>}

      {form && <Modal titulo={form.id ? `OT ${form.numero}` : 'Nova ordem de transporte'} onFechar={() => setForm(null)} largo>
        <h3>Identificação e operação</h3>
        <FormVeiculo v={form} setV={setForm} aux={aux} />
        <div className="form">
          <label>Modal<select value={form.modal} onChange={e => setForm({ ...form, modal: e.target.value })}>{MODAIS.map(m => <option key={m}>{m}</option>)}</select></label>
          <label className="span2">Origem<input value={form.origem ?? ''} onChange={e => setForm({ ...form, origem: e.target.value })} /></label>
          <label>Entrega prevista<input type="date" value={form.entrega_prevista ?? ''} onChange={e => setForm({ ...form, entrega_prevista: e.target.value })} /></label>
          <label className="span3">Rota prevista<input value={form.rota_prevista ?? ''} onChange={e => setForm({ ...form, rota_prevista: e.target.value })} /></label>
          <label>Frete previsto<input type="number" step="0.01" value={form.valor_frete_previsto} onChange={e => setForm({ ...form, valor_frete_previsto: Number(e.target.value) })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/ordens/${form.id}` : `${B}/ordens`, {
          method: form.id ? 'PUT' : 'POST', body: { transportadora_id: form.transportadora_id, modal: form.modal, capacidade_kg: form.capacidade_kg, origem: nulo(form.origem), rota_prevista: nulo(form.rota_prevista),
            entrega_prevista: nulo(form.entrega_prevista), valor_frete_previsto: form.valor_frete_previsto, ...corpoVeiculo({ veiculo_placa: form.veiculo_placa, motorista_nome: form.motorista_nome, motorista_cpf: form.motorista_cpf }) },
        }).then((o: any) => { setSel(o); setForm(null); carregar() }), setErro)}>Salvar</button></div>
      </Modal>}

      {doc && <Modal titulo="Incluir NF/pedido na ordem" onFechar={() => setDoc(null)} largo>
        <div className="form">
          <label className="span4">Documento<Sel itens={aux('pedidos')} value={doc.movimento_id} vazio="Selecione…" rotulo={pedidoRotulo} onChange={carregarSaldo} /></label>
          <label>Janela início<input type="time" value={doc.janela_inicio} onChange={e => setDoc({ ...doc, janela_inicio: e.target.value })} /></label>
          <label>Janela fim<input type="time" value={doc.janela_fim} onChange={e => setDoc({ ...doc, janela_fim: e.target.value })} /></label>
          <label>Volumes<input type="number" min={1} value={doc.volumes} onChange={e => setDoc({ ...doc, volumes: Number(e.target.value) })} /></label>
        </div>
        {doc.itens.length > 0 && <div className="tabela"><table>
          <thead><tr><th>Item</th><th>Produto</th><th className="num">Pedido</th><th className="num">Saldo a entregar</th><th>Quantidade desta entrega</th></tr></thead>
          <tbody>{doc.itens.map((i: any, k: number) => <tr key={i.movimento_item_id}><td>{i.item}</td><td>{i.produto}</td><td className="num">{num(i.quantidade, 0)}</td><td className="num">{num(i.saldo, 0)}</td>
            <td><input type="number" value={i.quantidade} onChange={e => setDoc({ ...doc, itens: doc.itens.map((x: any, j: number) => j === k ? { ...x, quantidade: e.target.value } : x) })} /></td></tr>)}</tbody>
        </table></div>}
        <p className="muted">Entrega parcial: informe menos que o saldo; o restante fica disponível para outra ordem.</p>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/ordens/${sel.id}/documentos`, {
          body: { movimento_id: doc.movimento_id, janela_inicio: nulo(doc.janela_inicio), janela_fim: nulo(doc.janela_fim), volumes: doc.volumes,
            itens: doc.itens.map((i: any) => ({ movimento_item_id: i.movimento_item_id, quantidade: Number(i.quantidade || 0) })) },
        }).then(setSel), setErro, () => { setDoc(null); carregar() })}>Incluir</button></div>
      </Modal>}

      {fiscais && <Modal titulo="Documentos fiscais do transporte" onFechar={() => setFiscais(null)}>
        <div className="form">
          <label className="span4">Chave do CT-e<input value={fiscais.chave_cte} onChange={e => setFiscais({ ...fiscais, chave_cte: e.target.value })} /></label>
          <label className="span4">Chave do MDF-e<input value={fiscais.chave_mdfe} onChange={e => setFiscais({ ...fiscais, chave_mdfe: e.target.value })} /></label>
        </div>
        <p className="muted">CT-e/MDF-e emitidos pelo ERP ficam em Fiscal; aqui só o vínculo. Frota própria interestadual exige MDF-e para despachar.</p>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/ordens/${sel.id}/documentos-fiscais`, { body: { chave_cte: nulo(fiscais.chave_cte), chave_mdfe: nulo(fiscais.chave_mdfe) } }).then(setSel), setErro, () => setFiscais(null))}>Vincular</button></div>
      </Modal>}
    </>
  )
}

// ---- Roteirização (ERP-0083) ---------------------------------------------------------------------------

export function Roteirizacao() {
  const aux = useAux(['pedidos', 'transportadoras'])
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [veiculo, setVeiculo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/roteiros`).then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  const post = (caminho: string, body?: any) => tentar(() => api(`${B}/roteiros/${sel.id}/${caminho}`, { method: 'POST', body }), setErro, carregar)
  const salvar = () => tentar(() => api(form.id ? `${B}/roteiros/${form.id}` : `${B}/roteiros`, {
    method: form.id ? 'PUT' : 'POST', body: { ...form, restricoes: nulo(form.restricoes), paradas: form.paradas.filter((p: any) => p.movimento_id).map((p: any) => ({
      movimento_id: p.movimento_id, latitude: Number(p.latitude), longitude: Number(p.longitude), janela_inicio: nulo(p.janela_inicio), janela_fim: nulo(p.janela_fim), volume_m3: Number(p.volume_m3 || 0) })) },
  }), setErro, () => { setForm(null); carregar() })
  const parada = { movimento_id: null, latitude: '', longitude: '', janela_inicio: '', janela_fim: '', volume_m3: 0 }
  return (
    <>
      <div className="topo"><h1>Roteirização</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ data: hoje(1), centro_distribuicao: '', cd_latitude: '', cd_longitude: '', hora_saida: '08:00', velocidade_media_kmh: 40, tempo_parada_min: 15, capacidade_kg: '', capacidade_m3: 0, retorna_cd: true, restricoes: '', paradas: [parada] })}>Novo roteiro</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Sequência sugerida pelo vizinho mais próximo respeitando janelas de entrega e a capacidade do veículo; distância rodoviária estimada (linha reta × 1,3).</p>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Data</th><th>Centro de distribuição</th><th className="num">Paradas</th><th className="num">Peso / capacidade</th><th className="num">Distância</th><th className="num">Duração</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => (
          <tr key={r.id} className={sel?.id === r.id ? 'selecionada' : 'clicavel'} onClick={() => setSel(r)}>
            <td>{r.numero}</td><td>{dataBR(r.data)}</td><td>{r.centro_distribuicao}</td><td className="num">{r.paradas.length}</td>
            <td className="num">{num(r.peso_total, 0)} / {num(r.capacidade_kg, 0)} kg</td><td className="num">{num(r.distancia_prevista_km, 1)} km</td><td className="num">{Math.floor(r.duracao_prevista_min / 60)}h{String(r.duracao_prevista_min % 60).padStart(2, '0')}</td><td><Situacao s={r.estado} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum roteiro.</div>}</div>
      {sel && <div className="card">
        <h3>Roteiro {sel.numero} — sequência</h3>
        <div className="botoes">
          {['RASCUNHO', 'SUGERIDO'].includes(sel.estado) && <>
            <button onClick={() => setForm({ ...sel, restricoes: sel.restricoes ?? '', paradas: sel.paradas.map((p: any) => ({ ...p, janela_inicio: p.janela_inicio ?? '', janela_fim: p.janela_fim ?? '' })) })}>Alterar</button>
            <button className="primario" onClick={() => post('otimizar')}>Sugerir sequência</button></>}
          {sel.estado === 'SUGERIDO' && <button className="primario" onClick={async () => {
            const fora = sel.paradas.some((p: any) => p.dentro_janela === false)
            const just = fora ? await pedirTexto('Há paradas fora da janela: justifique a aprovação') : ''
            if (just !== null && (await confirmar('Aprovar a rota?'))) post('aprovar', { justificativa: just || null })
          }}>Aprovar rota</button>}
          {sel.estado === 'APROVADO' && <button className="primario" onClick={() => setVeiculo({ transportadora_id: null, veiculo_placa: '', motorista_nome: '', motorista_cpf: '' })}>Gerar ordem de transporte</button>}
          {!['PROGRAMADO', 'CANCELADO'].includes(sel.estado) && <button className="perigo" onClick={async () => (await confirmar('Cancelar o roteiro?')) && post('cancelar')}>Cancelar</button>}
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Seq.</th><th>Cliente / endereço</th><th>Janela</th><th>Chegada prevista</th><th className="num">Km do trecho</th><th className="num">Peso</th><th>Janela atendida</th></tr></thead>
          <tbody>{sel.paradas.map((p: any) => (
            <tr key={p.id} className={p.dentro_janela === false ? 'alerta' : ''}><td>{p.sequencia ?? '—'}</td><td>{p.endereco}</td><td>{p.janela_inicio ? `${p.janela_inicio}–${p.janela_fim ?? ''}` : 'livre'}</td>
              <td>{p.chegada_prevista ?? '—'}</td><td className="num">{p.distancia_anterior_km != null ? num(p.distancia_anterior_km, 1) : '—'}</td><td className="num">{num(p.peso)}</td>
              <td>{p.dentro_janela == null ? '—' : p.dentro_janela ? 'Sim' : 'Fora da janela'}</td></tr>
          ))}</tbody>
        </table></div>
        {sel.justificativa_fora_janela && <p className="aviso">Aprovado fora da janela: {sel.justificativa_fora_janela}</p>}
      </div>}

      {form && <Modal titulo={form.id ? `Roteiro ${form.numero}` : 'Novo roteiro'} onFechar={() => setForm(null)} largo>
        <h3>Identificação e operação</h3>
        <div className="form">
          <label>Data<input type="date" value={form.data} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
          <label className="span3">Centro de distribuição<input value={form.centro_distribuicao} onChange={e => setForm({ ...form, centro_distribuicao: e.target.value })} /></label>
          <label>Latitude do CD<input type="number" step="0.000001" value={form.cd_latitude} onChange={e => setForm({ ...form, cd_latitude: e.target.value })} /></label>
          <label>Longitude do CD<input type="number" step="0.000001" value={form.cd_longitude} onChange={e => setForm({ ...form, cd_longitude: e.target.value })} /></label>
          <label>Saída<input type="time" value={form.hora_saida} onChange={e => setForm({ ...form, hora_saida: e.target.value })} /></label>
          <label>Velocidade média (km/h)<input type="number" value={form.velocidade_media_kmh} onChange={e => setForm({ ...form, velocidade_media_kmh: Number(e.target.value) })} /></label>
          <label>Tempo por parada (min)<input type="number" value={form.tempo_parada_min} onChange={e => setForm({ ...form, tempo_parada_min: Number(e.target.value) })} /></label>
          <label>Capacidade (kg)<input type="number" value={form.capacidade_kg} onChange={e => setForm({ ...form, capacidade_kg: e.target.value })} /></label>
          <label>Capacidade (m³)<input type="number" value={form.capacidade_m3} onChange={e => setForm({ ...form, capacidade_m3: Number(e.target.value) })} /></label>
          <label className="check"><input type="checkbox" checked={form.retorna_cd} onChange={e => setForm({ ...form, retorna_cd: e.target.checked })} />Retorna ao CD</label>
          <label className="span4">Restrições<input value={form.restricoes} onChange={e => setForm({ ...form, restricoes: e.target.value })} /></label>
        </div>
        <h3>Paradas (pedidos)</h3>
        <div className="tabela"><table>
          <thead><tr><th>Pedido</th><th>Latitude</th><th>Longitude</th><th>Janela início</th><th>Janela fim</th><th>Volume m³</th><th></th></tr></thead>
          <tbody>{form.paradas.map((p: any, i: number) => {
            const sp = (k: string, v: any) => setForm({ ...form, paradas: form.paradas.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><Sel itens={aux('pedidos')} value={p.movimento_id} vazio="Pedido…" rotulo={pedidoRotulo} onChange={v => sp('movimento_id', v)} /></td>
              <td><input type="number" step="0.000001" value={p.latitude} onChange={e => sp('latitude', e.target.value)} /></td>
              <td><input type="number" step="0.000001" value={p.longitude} onChange={e => sp('longitude', e.target.value)} /></td>
              <td><input type="time" value={p.janela_inicio} onChange={e => sp('janela_inicio', e.target.value)} /></td>
              <td><input type="time" value={p.janela_fim} onChange={e => sp('janela_fim', e.target.value)} /></td>
              <td><input type="number" step="0.01" value={p.volume_m3} onChange={e => sp('volume_m3', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, paradas: form.paradas.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, paradas: [...form.paradas, parada] })}>Nova parada</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}

      {veiculo && <Modal titulo="Gerar ordem de transporte" onFechar={() => setVeiculo(null)}>
        <FormVeiculo v={veiculo} setV={setVeiculo} aux={aux} />
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/roteiros/${sel.id}/gerar-ordem`, { body: corpoVeiculo(veiculo) }), setErro, () => { setVeiculo(null); carregar() })}>Gerar</button></div>
      </Modal>}
    </>
  )
}

// ---- Romaneio de carga (ERP-0084) ----------------------------------------------------------------------

export function Romaneios() {
  const aux = useAux(['ordens'])
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [ordem, setOrdem] = useState<number | null>(null)
  const [etiqueta, setEtiqueta] = useState('')
  const [fechar, setFechar] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/romaneios`).then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  const post = async (caminho: string, body?: any, msg?: string) => {
    if (msg && !(await confirmar(msg))) return
    tentar(() => api(`${B}/romaneios/${sel.id}/${caminho}`, { method: 'POST', body }), setErro, carregar)
  }
  return (
    <>
      <div className="topo"><h1>Romaneio de carga</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <Sel itens={aux('ordens').filter(o => o.estado === 'ABERTA')} value={ordem} vazio="Ordem aberta…" rotulo={ordemRotulo} onChange={setOrdem} />
          <button className="primario" disabled={!ordem} onClick={() => tentar(() => api(`${B}/romaneios`, { body: { ordem_id: ordem } }), setErro, carregar)}>Gerar romaneio</button>
        </div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>OT</th><th>Transportadora</th><th>Veículo</th><th>Motorista</th><th className="num">Volumes conferidos</th><th className="num">Peso bruto</th><th>Lacre</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => (
          <tr key={r.id} className={sel?.id === r.id ? 'selecionada' : 'clicavel'} onClick={() => setSel(r)}>
            <td>{r.numero}</td><td>{r.ordem_numero}</td><td>{r.transportadora}</td><td>{r.veiculo_placa ?? '—'}</td><td>{r.motorista_nome ?? '—'}</td>
            <td className="num">{r.conferidos}/{r.total_volumes}</td><td className="num">{num(r.peso_bruto)} kg</td><td>{r.lacre ?? '—'}</td><td><Situacao s={r.estado} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum romaneio.</div>}</div>
      {sel && <div className="card">
        <h3>Romaneio {sel.numero} — pedidos {sel.pedidos.join(', ')}</h3>
        {sel.estado === 'ABERTO' && <div className="filtros">
          <input autoFocus placeholder="Bipe ou digite a etiqueta do volume" value={etiqueta} onChange={e => setEtiqueta(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && etiqueta) { post('conferir', { etiqueta }); setEtiqueta('') } }} />
          <button onClick={() => { post('conferir', { etiqueta }); setEtiqueta('') }}>Conferir</button>
        </div>}
        <div className="botoes">
          {sel.estado === 'ABERTO' && <button className="primario" onClick={() => setFechar({ conferente: '', assinatura: null, lacre: sel.lacre ?? '' })}>Fechar conferência</button>}
          {sel.estado === 'CONFERIDO' && <button className="primario" onClick={() => post('expedir', undefined, 'Expedir a carga e despachar a ordem?')}>Expedir</button>}
          {['ABERTO', 'CONFERIDO'].includes(sel.estado) && <button className="perigo" onClick={() => post('cancelar', undefined, 'Cancelar o romaneio?')}>Cancelar</button>}
        </div>
        {sel.conferente_nome && <p className="muted">Conferido por {sel.conferente_nome} em {dataHora(sel.conferido_em)}</p>}
        <div className="tabela"><table>
          <thead><tr><th>Etiqueta</th><th className="num">Peso</th><th>Conferido</th></tr></thead>
          <tbody>{sel.volumes.map((v: any) => <tr key={v.id}><td>{v.etiqueta}</td><td className="num">{num(v.peso)} kg</td><td>{v.conferido ? `Sim, ${dataHora(v.conferido_em)}` : 'Não'}</td></tr>)}</tbody>
        </table></div>
      </div>}
      {fechar && <Modal titulo="Fechar conferência" onFechar={() => setFechar(null)}>
        <div className="form">
          <label className="span2">Conferente<input value={fechar.conferente} onChange={e => setFechar({ ...fechar, conferente: e.target.value })} /></label>
          <label className="span2">Lacre<input value={fechar.lacre} onChange={e => setFechar({ ...fechar, lacre: e.target.value })} /></label>
        </div>
        <h3>Assinatura do conferente</h3>
        <Assinatura onChange={v => setFechar((f: any) => ({ ...f, assinatura: v }))} />
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/romaneios/${sel.id}/fechar`, { body: { ...fechar, assinatura: fechar.assinatura ?? '' } }), setErro, () => { setFechar(null); carregar() })}>Confirmar</button></div>
      </Modal>}
    </>
  )
}

// ---- Rastreamento de cargas (ERP-0085) ------------------------------------------------------------------

export function Rastreamento() {
  const [codigo, setCodigo] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [evento, setEvento] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/rastreamento${codigo ? `?codigo=${encodeURIComponent(codigo)}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [codigo])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/ordens/${id}`).then(setSel).catch(e => setErro(e.message))
  return (
    <>
      <div className="topo"><h1>Rastreamento de cargas</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><input placeholder="Código de rastreio" value={codigo} onChange={e => setCodigo(e.target.value.toUpperCase())} /></div>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Pedidos</th><th>Transportadora</th><th>Última localização</th><th>Último evento</th><th>Previsão de chegada</th><th>Ocorrência</th><th>Status</th></tr></thead>
        <tbody>{lista.map(o => (
          <tr key={o.id} className={o.atrasada ? 'alerta clicavel' : 'clicavel'} onClick={() => abrir(o.id)}>
            <td>{o.codigo_rastreio}</td><td>{o.pedidos.join(', ')}</td><td>{o.transportadora}</td><td>{o.ultimo_local ?? '—'}</td><td>{dataHora(o.ultimo_evento_em)}</td>
            <td>{dataHora(o.previsao_chegada)}{o.atrasada ? ' (atrasada)' : ''}</td><td>{o.ocorrencia ?? '—'}</td><td><Situacao s={o.estado} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma carga despachada.</div>}</div>
      {sel && <div className="card">
        <h3>{sel.codigo_rastreio} — eventos</h3>
        {sel.estado === 'EM_TRANSITO' && <div className="botoes"><button className="primario" onClick={() => setEvento({ status: 'EM_TRANSITO', local: '', data_hora: '', descricao: '', previsao_chegada: '', evidencia: null, origem: 'MANUAL' })}>Registrar evento</button></div>}
        <div className="tabela"><table>
          <thead><tr><th>Data</th><th>Local</th><th>Status</th><th>Descrição</th><th>Origem</th><th>Evidência</th></tr></thead>
          <tbody>{sel.eventos.map((e: any) => <tr key={e.id}><td>{dataHora(e.data_hora)}</td><td>{e.local}</td><td><Situacao s={e.status} /></td><td>{e.descricao}</td><td>{e.origem}</td>
            <td>{e.evidencia ? <a href={e.evidencia} target="_blank" rel="noreferrer">ver</a> : '—'}</td></tr>)}</tbody>
        </table></div>
      </div>}
      {evento && <Modal titulo="Registrar evento de rastreio" onFechar={() => setEvento(null)}>
        <div className="form">
          <label>Status<select value={evento.status} onChange={e => setEvento({ ...evento, status: e.target.value })}>{['COLETADO', 'EM_TRANSITO', 'CHEGADA_UNIDADE', 'SAIU_PARA_ENTREGA', 'AGUARDANDO_RETIRADA'].map(s => <option key={s}>{s}</option>)}</select></label>
          <label className="span3">Local<input value={evento.local} onChange={e => setEvento({ ...evento, local: e.target.value })} /></label>
          <label className="span2">Data/hora (vazio = agora)<input type="datetime-local" value={evento.data_hora} onChange={e => setEvento({ ...evento, data_hora: e.target.value })} /></label>
          <label className="span2">Nova previsão de chegada<input type="datetime-local" value={evento.previsao_chegada} onChange={e => setEvento({ ...evento, previsao_chegada: e.target.value })} /></label>
          <label className="span4">Descrição<input value={evento.descricao} onChange={e => setEvento({ ...evento, descricao: e.target.value })} /></label>
          <label>Origem<select value={evento.origem} onChange={e => setEvento({ ...evento, origem: e.target.value })}><option>MANUAL</option><option>TRANSPORTADORA</option></select></label>
          <label className="span3">Evidência<Arquivo onChange={v => setEvento((x: any) => ({ ...x, evidencia: v }))} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/ordens/${sel.id}/eventos`, { body: { ...evento, data_hora: nulo(evento.data_hora), previsao_chegada: nulo(evento.previsao_chegada), descricao: nulo(evento.descricao) } }), setErro, () => { setEvento(null); abrir(sel.id); carregar() })}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ---- Containers (ERP-0086) -----------------------------------------------------------------------------

const PROXIMO_CONTAINER: Record<string, string> = { PLANEJADO: 'EMBARCADO', EMBARCADO: 'EM_TRANSITO', EM_TRANSITO: 'NO_PORTO', NO_PORTO: 'LIBERADO', LIBERADO: 'RECEBIDO' }

export function Containers() {
  const aux = useAux(['fornecedores', 'produtos', 'compras'])
  const [status, setStatus] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [carga, setCarga] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/containers${status ? `?status=${status}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [status])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/containers/${id}`).then(setSel).catch(e => setErro(e.message))
  const recarregar = () => { carregar(); if (sel) abrir(sel.id) }
  const avancar = async (novo: string) => {
    const di = novo === 'LIBERADO' ? await pedirTexto('Número da DI/DUIMP') : null
    if (novo === 'LIBERADO' && !di) return
    if (!(await confirmar(`Mudar o container para ${novo}?`))) return
    tentar(() => api(`${B}/containers/${sel.id}/status`, { body: { status: novo, numero_di: di } }), setErro, recarregar)
  }
  return (
    <>
      <div className="topo"><h1>Containers</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ codigo: '', tipo: '40HC', fornecedor_id: null, booking: '', navio: '', porto_embarque: '', porto_destino: '', capacidade_kg: '', capacidade_m3: '', etd: hoje(), eta: hoje(30) })}>Novo container</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todos</option>{['PLANEJADO', 'EMBARCADO', 'EM_TRANSITO', 'NO_PORTO', 'LIBERADO', 'RECEBIDO', 'CANCELADO'].map(s => <option key={s}>{s}</option>)}</select></div>
      <div className="tabela"><table>
        <thead><tr><th>Container</th><th>Tipo</th><th>Fornecedor</th><th>Embarque → destino</th><th>ETD</th><th>ETA</th><th className="num">Peso carregado</th><th className="num">Ocupação</th><th>Status</th></tr></thead>
        <tbody>{lista.map(c => (
          <tr key={c.id} className={sel?.id === c.id ? 'selecionada' : 'clicavel'} onClick={() => abrir(c.id)}>
            <td>{c.codigo}</td><td>{c.tipo}</td><td>{c.fornecedor}</td><td>{c.porto_embarque} → {c.porto_destino}</td><td>{dataBR(c.etd)}</td><td>{dataBR(c.eta)}</td>
            <td className="num">{num(c.peso_carregado)} kg</td><td className="num">{num(c.ocupacao_peso, 1)}% / {num(c.ocupacao_volume, 1)}% m³</td><td><Situacao s={c.status} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum container.</div>}</div>
      {sel && <div className="card">
        <h3>{sel.codigo} — {sel.navio ?? 'navio a definir'} {sel.numero_di ? `· DI ${sel.numero_di}` : ''}</h3>
        <div className="botoes">
          {!['RECEBIDO', 'CANCELADO'].includes(sel.status) && <button onClick={() => setForm({ ...sel, booking: sel.booking ?? '', navio: sel.navio ?? '' })}>Alterar</button>}
          {sel.status === 'PLANEJADO' && <button onClick={() => setCarga({ movimento_id: null, referencia_oc: '', produto_id: null, quantidade: '', peso: '', volume_m3: 0 })}>Incluir carga</button>}
          {PROXIMO_CONTAINER[sel.status] && <button className="primario" onClick={() => avancar(PROXIMO_CONTAINER[sel.status])}>Marcar {PROXIMO_CONTAINER[sel.status]}</button>}
          {sel.status === 'PLANEJADO' && <button className="perigo" onClick={() => avancar('CANCELADO')}>Cancelar</button>}
        </div>
        <div className="tabela"><table>
          <thead><tr><th>OC</th><th>SKU</th><th className="num">Quantidade</th><th className="num">Peso</th><th className="num">Volume m³</th><th></th></tr></thead>
          <tbody>{sel.cargas.map((x: any) => <tr key={x.id}><td>{x.referencia_oc ?? '—'}</td><td>{aux('produtos').find(p => p.id === x.produto_id)?.codigo ?? x.produto_id}</td>
            <td className="num">{num(x.quantidade, 0)}</td><td className="num">{num(x.peso)}</td><td className="num">{num(x.volume_m3)}</td>
            <td>{sel.status === 'PLANEJADO' && <button className="pequeno" onClick={async () => (await confirmar('Retirar a carga?')) && tentar(() => api(`${B}/containers/${sel.id}/cargas/${x.id}`, { method: 'DELETE' }), setErro, recarregar)}>Retirar</button>}</td></tr>)}</tbody>
        </table></div>
        <h3>Eventos de tracking</h3>
        <div className="tabela"><table>
          <thead><tr><th>Data</th><th>Local</th><th>Status</th><th>Evidência</th></tr></thead>
          <tbody>{sel.eventos.map((e: any) => <tr key={e.id}><td>{dataHora(e.data_hora)}</td><td>{e.local}</td><td>{e.descricao ?? e.status}</td><td>{e.evidencia ? 'sim' : '—'}</td></tr>)}</tbody>
        </table></div>
      </div>}
      {form && <Modal titulo={form.id ? `Container ${form.codigo}` : 'Novo container'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>ID container (ISO 6346)<input maxLength={11} value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value.toUpperCase() })} /></label>
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{['20DC', '40DC', '40HC', '20RF', '40RF'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span2">Fornecedor de origem<Sel itens={aux('fornecedores')} value={form.fornecedor_id} vazio="Selecione…" onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label>Booking<input value={form.booking} onChange={e => setForm({ ...form, booking: e.target.value })} /></label>
          <label>Navio<input value={form.navio} onChange={e => setForm({ ...form, navio: e.target.value })} /></label>
          <label>Porto de embarque<input value={form.porto_embarque} onChange={e => setForm({ ...form, porto_embarque: e.target.value })} /></label>
          <label>Porto de destino<input value={form.porto_destino} onChange={e => setForm({ ...form, porto_destino: e.target.value })} /></label>
          <label>Capacidade kg (vazio = do tipo)<input type="number" value={form.capacidade_kg ?? ''} onChange={e => setForm({ ...form, capacidade_kg: e.target.value })} /></label>
          <label>Capacidade m³<input type="number" value={form.capacidade_m3 ?? ''} onChange={e => setForm({ ...form, capacidade_m3: e.target.value })} /></label>
          <label>ETD<input type="date" value={form.etd} onChange={e => setForm({ ...form, etd: e.target.value })} /></label>
          <label>ETA<input type="date" value={form.eta} onChange={e => setForm({ ...form, eta: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/containers/${form.id}` : `${B}/containers`, {
          method: form.id ? 'PUT' : 'POST', body: { codigo: form.codigo, tipo: form.tipo, fornecedor_id: form.fornecedor_id, booking: nulo(form.booking), navio: nulo(form.navio), porto_embarque: form.porto_embarque,
            porto_destino: form.porto_destino, capacidade_kg: form.capacidade_kg ? Number(form.capacidade_kg) : null, capacidade_m3: form.capacidade_m3 ? Number(form.capacidade_m3) : null, etd: form.etd, eta: form.eta },
        }), setErro, () => { setForm(null); recarregar() })}>Salvar</button></div>
      </Modal>}
      {carga && <Modal titulo="Incluir carga no container" onFechar={() => setCarga(null)}>
        <div className="form">
          <label className="span4">Ordem de compra<Sel itens={aux('compras').filter(m => m.parceiro_id === sel.fornecedor_id)} value={carga.movimento_id} vazio="Sem OC do ERP" rotulo={pedidoRotulo} onChange={v => setCarga({ ...carga, movimento_id: v })} /></label>
          <label className="span2">Referência OC<input value={carga.referencia_oc} onChange={e => setCarga({ ...carga, referencia_oc: e.target.value })} /></label>
          <label className="span2">SKU<Sel itens={aux('produtos')} value={carga.produto_id} vazio="Produto…" onChange={v => setCarga({ ...carga, produto_id: v })} /></label>
          <label>Quantidade<input type="number" value={carga.quantidade} onChange={e => setCarga({ ...carga, quantidade: e.target.value })} /></label>
          <label>Peso (vazio = do cadastro)<input type="number" value={carga.peso} onChange={e => setCarga({ ...carga, peso: e.target.value })} /></label>
          <label>Volume m³<input type="number" step="0.01" value={carga.volume_m3} onChange={e => setCarga({ ...carga, volume_m3: Number(e.target.value) })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/containers/${sel.id}/cargas`, { body: { ...carga, referencia_oc: nulo(carga.referencia_oc), quantidade: Number(carga.quantidade), peso: carga.peso ? Number(carga.peso) : null } }).then(setSel), setErro, () => { setCarga(null); recarregar() })}>Incluir</button></div>
      </Modal>}
    </>
  )
}

// ---- Consolidação de cargas (ERP-0087) ------------------------------------------------------------------

export function Consolidacao() {
  const aux = useAux(['pedidos', 'transportadoras'])
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [pedido, setPedido] = useState<number | null>(null)
  const [veiculo, setVeiculo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/consolidacoes`).then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  const post = (caminho: string, body?: any) => tentar(() => api(`${B}/consolidacoes/${sel.id}/${caminho}`, { method: 'POST', body }), setErro, carregar)
  const nomePedido = (id: number) => { const m = aux('pedidos').find(x => x.id === id); return m ? `${m.tipo_codigo} nº ${m.numero ?? m.id} — ${m.parceiro_nome}` : `#${id}` }
  return (
    <>
      <div className="topo"><h1>Consolidação de cargas</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ origem: '', destino_uf: '', destino_cidade: '', capacidade_kg: '', capacidade_m3: 0, criterio_rateio: 'PESO', custo_total: 0 })}>Nova consolidação</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Origem comum</th><th>Destino</th><th className="num">Pedidos</th><th className="num">Peso / capacidade</th><th className="num">Volume</th><th className="num">Custo</th><th>Rateio</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => (
          <tr key={c.id} className={sel?.id === c.id ? 'selecionada' : 'clicavel'} onClick={() => setSel(c)}>
            <td>{c.numero}</td><td>{c.origem}</td><td>{c.destino_cidade ? `${c.destino_cidade}/` : ''}{c.destino_uf}</td><td className="num">{c.pedidos}</td>
            <td className="num">{num(c.peso_total, 0)} / {num(c.capacidade_kg, 0)} kg</td><td className="num">{num(c.volume_total)} m³</td><td className="num">{brl(c.custo_total)}</td><td>{c.criterio_rateio}</td><td><Situacao s={c.estado} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma consolidação.</div>}</div>
      {sel && <div className="card">
        <h3>Consolidação {sel.numero} — capacidade disponível {num(sel.capacidade_disponivel_kg, 0)} kg</h3>
        <div className="botoes">
          {sel.estado === 'ABERTA' && <>
            <button onClick={() => setForm({ ...sel, destino_cidade: sel.destino_cidade ?? '' })}>Alterar</button>
            <Sel itens={aux('pedidos')} value={pedido} vazio="Pedido a consolidar…" rotulo={pedidoRotulo} onChange={setPedido} />
            <button disabled={!pedido} onClick={() => { post('pedidos', { movimento_id: pedido }); setPedido(null) }}>Incluir pedido</button>
            <button className="primario" onClick={async () => { const v = await pedirTexto('Custo total do frete consolidado', String(sel.custo_total)); if (v !== null && (await confirmar('Fechar a consolidação e ratear o custo?'))) post('fechar', { custo_total: Number(v) }) }}>Fechar e ratear</button></>}
          {sel.estado === 'FECHADA' && <button className="primario" onClick={() => setVeiculo({ transportadora_id: null, veiculo_placa: '', motorista_nome: '', motorista_cpf: '' })}>Programar transporte</button>}
          {['ABERTA', 'FECHADA'].includes(sel.estado) && <button className="perigo" onClick={async () => (await confirmar('Cancelar a consolidação?')) && post('cancelar')}>Cancelar</button>}
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Seq.</th><th>Pedido</th><th>Item</th><th className="num">Qtd</th><th className="num">Peso</th><th className="num">Volume</th><th className="num">Valor</th><th className="num">Custo rateado</th><th></th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.sequencia}</td><td>{nomePedido(i.movimento_id)}</td><td>{i.produto_id}</td><td className="num">{num(i.quantidade, 0)}</td>
            <td className="num">{num(i.peso)}</td><td className="num">{num(i.volume_m3)}</td><td className="num">{brl(i.valor)}</td><td className="num">{brl(i.custo_rateado)}</td>
            <td>{sel.estado === 'ABERTA' && <button className="pequeno" onClick={async () => (await confirmar('Retirar este pedido?')) && tentar(() => api(`${B}/consolidacoes/${sel.id}/pedidos/${i.movimento_id}`, { method: 'DELETE' }), setErro, carregar)}>Retirar pedido</button>}</td></tr>)}</tbody>
        </table></div>
      </div>}
      {form && <Modal titulo={form.id ? `Consolidação ${form.numero}` : 'Nova consolidação'} onFechar={() => setForm(null)}>
        <div className="form">
          <label className="span2">Origem comum<input value={form.origem} onChange={e => setForm({ ...form, origem: e.target.value })} /></label>
          <label>UF destino<input maxLength={2} value={form.destino_uf} onChange={e => setForm({ ...form, destino_uf: e.target.value.toUpperCase() })} /></label>
          <label>Cidade destino<input value={form.destino_cidade} onChange={e => setForm({ ...form, destino_cidade: e.target.value })} /></label>
          <label>Capacidade (kg)<input type="number" value={form.capacidade_kg} onChange={e => setForm({ ...form, capacidade_kg: e.target.value })} /></label>
          <label>Capacidade (m³)<input type="number" value={form.capacidade_m3} onChange={e => setForm({ ...form, capacidade_m3: Number(e.target.value) })} /></label>
          <label>Rateio do custo<select value={form.criterio_rateio} onChange={e => setForm({ ...form, criterio_rateio: e.target.value })}><option>PESO</option><option>VALOR</option><option>VOLUME</option></select></label>
          <label>Custo total<input type="number" step="0.01" value={form.custo_total} onChange={e => setForm({ ...form, custo_total: Number(e.target.value) })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/consolidacoes/${form.id}` : `${B}/consolidacoes`, {
          method: form.id ? 'PUT' : 'POST', body: { origem: form.origem, destino_uf: form.destino_uf, destino_cidade: nulo(form.destino_cidade), capacidade_kg: Number(form.capacidade_kg), capacidade_m3: form.capacidade_m3, criterio_rateio: form.criterio_rateio, custo_total: form.custo_total },
        }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}
      {veiculo && <Modal titulo="Programar transporte da consolidação" onFechar={() => setVeiculo(null)}>
        <FormVeiculo v={veiculo} setV={setVeiculo} aux={aux} />
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/consolidacoes/${sel.id}/programar`, { body: corpoVeiculo(veiculo) }), setErro, () => { setVeiculo(null); carregar() })}>Gerar ordem</button></div>
      </Modal>}
    </>
  )
}

// ---- Ocorrências de transporte (ERP-0088) ---------------------------------------------------------------

const TIPOS_OCORRENCIA = ['ATRASO', 'AVARIA', 'EXTRAVIO', 'RECUSA', 'CLIENTE_AUSENTE', 'ENDERECO_NAO_LOCALIZADO', 'ROUBO', 'OUTRA']

export function Ocorrencias() {
  const aux = useAux(['ordens'])
  const [estado, setEstado] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [paradas, setParadas] = useState<any[]>([])
  const [acao, setAcao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/ocorrencias${estado ? `?estado=${estado}` : ''}`).then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message))
  }, [estado])
  useEffect(carregar, [carregar])
  useEffect(() => {
    if (form?.ordem_id && !form.id) api(`${B}/ordens/${form.ordem_id}`).then((o: any) => setParadas(o.paradas)).catch(() => setParadas([]))
  }, [form?.ordem_id, form?.id])
  const post = (caminho: string, body?: any) => tentar(() => api(`${B}/ocorrencias/${sel.id}/${caminho}`, { method: 'POST', body }), setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Ocorrências de transporte</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ ordem_id: null, parada_id: null, tipo: 'ATRASO', local: '', descricao: '', impacto_prazo_horas: 0, responsavel_tratativa: '', previsao_resolucao: '', foto: null, valor_prejuizo: 0, cobrar_transportadora: false })}>Nova ocorrência</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todas</option>{['ABERTA', 'EM_TRATATIVA', 'RESOLVIDA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></div>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>OT</th><th>Tipo</th><th>Data</th><th>Local</th><th>Transportadora</th><th className="num">Impacto (h)</th><th>Responsável</th><th>Previsão</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => (
          <tr key={o.id} className={sel?.id === o.id ? 'selecionada' : 'clicavel'} onClick={() => setSel(o)}>
            <td>{o.numero}</td><td>{o.ordem_numero}</td><td>{o.tipo}</td><td>{dataHora(o.data)}</td><td>{o.local}</td><td>{o.transportadora}</td>
            <td className="num">{o.impacto_prazo_horas}</td><td>{o.responsavel_tratativa ?? '—'}</td><td>{dataBR(o.previsao_resolucao)}</td><td><Situacao s={o.estado} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma ocorrência.</div>}</div>
      {sel && <div className="card">
        <h3>Ocorrência {sel.numero} — {sel.tipo}</h3>
        <p>{sel.descricao}</p>
        {sel.foto && <p><a href={sel.foto} target="_blank" rel="noreferrer">Ver foto</a></p>}
        {sel.valor_prejuizo > 0 && <p className="muted">Prejuízo {brl(sel.valor_prejuizo)}{sel.cobrar_transportadora ? ' — cobrado da transportadora' : ''}{sel.titulo_id ? ` (título ${sel.titulo_id})` : ''}</p>}
        {sel.solucao && <p className="aviso">Solução: {sel.solucao}</p>}
        <div className="botoes">
          {['ABERTA', 'EM_TRATATIVA'].includes(sel.estado) && <>
            <button onClick={() => setForm({ ...sel, responsavel_tratativa: sel.responsavel_tratativa ?? '', previsao_resolucao: sel.previsao_resolucao ?? '' })}>Alterar</button>
            <button onClick={() => setAcao({ responsavel: '', acao: '', prazo: hoje(1) })}>Nova ação</button>
            <button className="primario" onClick={async () => { const s = await pedirTexto('Solução'); if (s) post('resolver', { solucao: s }) }}>Resolver</button>
            <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento'); if (m) post('cancelar', { motivo: m }) }}>Cancelar</button></>}
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Responsável</th><th>Ação</th><th>Prazo</th><th>Status</th><th></th></tr></thead>
          <tbody>{sel.acoes.map((a: any) => <tr key={a.id} className={a.status === 'PENDENTE' && a.prazo < hoje() ? 'alerta' : ''}><td>{a.responsavel}</td><td>{a.acao}</td><td>{dataBR(a.prazo)}</td><td><Situacao s={a.status} /></td>
            <td>{a.status === 'PENDENTE' && <button className="pequeno" onClick={() => post(`acoes/${a.id}/concluir`)}>Concluir</button>}</td></tr>)}</tbody>
        </table>{sel.acoes.length === 0 && <div className="vazio">Sem ações de tratativa.</div>}</div>
      </div>}
      {form && <Modal titulo={form.id ? `Ocorrência ${form.numero}` : 'Nova ocorrência'} onFechar={() => setForm(null)} largo>
        <h3>Identificação e operação</h3>
        <div className="form">
          {!form.id && <>
            <label className="span2">Ordem de transporte<Sel itens={aux('ordens').filter(o => o.estado !== 'ABERTA' && o.estado !== 'CANCELADA')} value={form.ordem_id} vazio="Selecione…" rotulo={ordemRotulo} onChange={v => setForm({ ...form, ordem_id: v, parada_id: null })} /></label>
            <label className="span2">Entrega<Sel itens={paradas} value={form.parada_id} vazio="Toda a ordem" rotulo={p => `${p.sequencia}. ${p.documento} — ${p.cliente}`} onChange={v => setForm({ ...form, parada_id: v })} /></label>
            <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{TIPOS_OCORRENCIA.map(t => <option key={t}>{t}</option>)}</select></label>
            <label className="span2">Local<input value={form.local} onChange={e => setForm({ ...form, local: e.target.value })} /></label>
            <label>Impacto no prazo (h)<input type="number" value={form.impacto_prazo_horas} onChange={e => setForm({ ...form, impacto_prazo_horas: Number(e.target.value) })} /></label></>}
          <label className="span4">Descrição<textarea value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label className="span2">Responsável pela tratativa<input value={form.responsavel_tratativa} onChange={e => setForm({ ...form, responsavel_tratativa: e.target.value })} /></label>
          <label>Previsão de resolução<input type="date" value={form.previsao_resolucao} onChange={e => setForm({ ...form, previsao_resolucao: e.target.value })} /></label>
          <label>Valor do prejuízo<input type="number" step="0.01" value={form.valor_prejuizo} onChange={e => setForm({ ...form, valor_prejuizo: Number(e.target.value) })} /></label>
          <label className="check span2"><input type="checkbox" checked={form.cobrar_transportadora} onChange={e => setForm({ ...form, cobrar_transportadora: e.target.checked })} />Cobrar o prejuízo da transportadora</label>
        </div>
        <h3>Arquivos e evidências</h3>
        <div className="form"><label className="span4">Foto (obrigatória em avaria)<Arquivo onChange={v => setForm((f: any) => ({ ...f, foto: v }))} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => form.id
          ? api(`${B}/ocorrencias/${form.id}`, { method: 'PUT', body: { responsavel_tratativa: nulo(form.responsavel_tratativa), previsao_resolucao: nulo(form.previsao_resolucao), descricao: form.descricao, foto: form.foto, valor_prejuizo: form.valor_prejuizo, cobrar_transportadora: form.cobrar_transportadora } })
          : api(`${B}/ocorrencias`, { body: { ...form, responsavel_tratativa: nulo(form.responsavel_tratativa), previsao_resolucao: nulo(form.previsao_resolucao) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}
      {acao && <Modal titulo="Nova ação de tratativa" onFechar={() => setAcao(null)}>
        <div className="form">
          <label className="span2">Responsável<input value={acao.responsavel} onChange={e => setAcao({ ...acao, responsavel: e.target.value })} /></label>
          <label>Prazo<input type="date" value={acao.prazo} onChange={e => setAcao({ ...acao, prazo: e.target.value })} /></label>
          <label className="span4">Ação<input value={acao.acao} onChange={e => setAcao({ ...acao, acao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/ocorrencias/${sel.id}/acoes`, { body: acao }), setErro, () => { setAcao(null); carregar() })}>Incluir</button></div>
      </Modal>}
    </>
  )
}

// ---- Comprovante de entrega POD (ERP-0089) --------------------------------------------------------------

export function Comprovantes() {
  const [aba, setAba] = useState<'pendentes' | 'comprovantes'>('pendentes')
  const [pendentes, setPendentes] = useState<any[]>([])
  const [lista, setLista] = useState<any[]>([])
  const [pod, setPod] = useState<any | null>(null)
  const [ver, setVer] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/entregas?status=PENDENTE`).then(l => setPendentes(l.filter(p => p.ordem_estado === 'EM_TRANSITO'))).catch(e => setErro(e.message))
    api<any[]>(`${B}/comprovantes`).then(setLista).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  const abrirPod = (p: any) => setPod({ parada: p, recebedor_nome: '', recebedor_documento: '', assinatura: null, imagem_comprovante: null, documento_recebedor: null, ressalvas: '',
    geolocalizacao_consentida: false, latitude: null, longitude: null, data_efetiva: '',
    itens: p.itens.map((i: any) => ({ item_id: i.id, descricao: i.descricao, quantidade: i.quantidade, quantidade_entregue: i.quantidade, quantidade_aceita: i.quantidade, ocorrencia: '' })) })
  const consentir = (sim: boolean) => {
    if (!sim) { setPod({ ...pod, geolocalizacao_consentida: false, latitude: null, longitude: null }); return }
    navigator.geolocation?.getCurrentPosition(
      p => setPod((x: any) => ({ ...x, geolocalizacao_consentida: true, latitude: Number(p.coords.latitude.toFixed(6)), longitude: Number(p.coords.longitude.toFixed(6)) })),
      () => setPod((x: any) => ({ ...x, geolocalizacao_consentida: true })))
  }
  const registrar = () => tentar(() => api(`${B}/paradas/${pod.parada.id}/comprovante`, {
    body: { ...pod, parada: undefined, data_efetiva: nulo(pod.data_efetiva), ressalvas: nulo(pod.ressalvas),
      itens: pod.itens.map((i: any) => ({ item_id: i.item_id, quantidade_entregue: Number(i.quantidade_entregue), quantidade_aceita: Number(i.quantidade_aceita), ocorrencia: nulo(i.ocorrencia) })) },
  }), setErro, () => { setPod(null); carregar(); setAba('comprovantes') })
  const verificar = (id: number) => tentar(async () => {
    const [c, v] = await Promise.all([api(`${B}/comprovantes/${id}`), api(`${B}/comprovantes/${id}/verificar`)])
    setVer({ ...c, verificacao: v })
  }, setErro)
  return (
    <>
      <div className="topo"><h1>Comprovante de entrega (POD)</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas">
        <button className={aba === 'pendentes' ? 'ativa' : ''} onClick={() => setAba('pendentes')}>Entregas em rota ({pendentes.length})</button>
        <button className={aba === 'comprovantes' ? 'ativa' : ''} onClick={() => setAba('comprovantes')}>Comprovantes</button>
      </div>
      {aba === 'pendentes' && <div className="tabela"><table>
        <thead><tr><th>OT</th><th>Documento</th><th>Cliente</th><th>Destino</th><th>Previsão</th><th className="num">Volumes</th><th></th></tr></thead>
        <tbody>{pendentes.map(p => <tr key={p.id}><td>{p.ordem_numero}</td><td>{p.documento}</td><td>{p.cliente}</td><td>{p.cidade}/{p.uf}</td><td>{dataBR(p.previsao)}</td><td className="num">{p.volumes}</td>
          <td><button className="pequeno primario" onClick={() => abrirPod(p)}>Registrar entrega</button></td></tr>)}</tbody>
      </table>{pendentes.length === 0 && <div className="vazio">Nenhuma entrega em rota.</div>}</div>}
      {aba === 'comprovantes' && <div className="tabela"><table>
        <thead><tr><th>Documento</th><th>Cliente</th><th>Data efetiva</th><th>Recebedor</th><th>Ressalvas</th><th>Situação</th><th>Hash</th><th></th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id}><td>{c.documento}</td><td>{c.cliente}</td><td>{dataHora(c.data_efetiva)}</td><td>{c.recebedor_nome}</td><td>{c.ressalvas ?? '—'}</td>
          <td><Situacao s={c.status} /></td><td className="muted">{c.hash_conteudo.slice(0, 12)}…</td><td><button className="pequeno" onClick={() => verificar(c.id)}>Ver e verificar</button></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum comprovante.</div>}</div>}

      {pod && <Modal titulo={`Entrega — ${pod.parada.documento}`} onFechar={() => setPod(null)} largo>
        <h3>Identificação e operação</h3>
        <div className="form">
          <label>Data efetiva (vazio = agora)<input type="datetime-local" value={pod.data_efetiva} onChange={e => setPod({ ...pod, data_efetiva: e.target.value })} /></label>
          <label className="span2">Recebedor<input value={pod.recebedor_nome} onChange={e => setPod({ ...pod, recebedor_nome: e.target.value })} /></label>
          <label>CPF/CNPJ do recebedor<input value={pod.recebedor_documento} onChange={e => setPod({ ...pod, recebedor_documento: e.target.value })} /></label>
          <label className="span4">Ressalvas<input value={pod.ressalvas} onChange={e => setPod({ ...pod, ressalvas: e.target.value })} /></label>
          <label className="check span4"><input type="checkbox" checked={pod.geolocalizacao_consentida} onChange={e => consentir(e.target.checked)} />
            Recebedor consente com o registro da geolocalização {pod.latitude != null ? `(${pod.latitude}, ${pod.longitude})` : ''}</label>
        </div>
        <h3>Conferência</h3>
        <div className="tabela"><table>
          <thead><tr><th>Item</th><th className="num">Programado</th><th>Qtd entregue</th><th>Qtd aceita</th><th>Ocorrência</th></tr></thead>
          <tbody>{pod.itens.map((i: any, k: number) => {
            const si = (c: string, v: any) => setPod({ ...pod, itens: pod.itens.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={i.item_id}><td>{i.descricao}</td><td className="num">{num(i.quantidade, 0)}</td>
              <td><input type="number" value={i.quantidade_entregue} onChange={e => si('quantidade_entregue', e.target.value)} /></td>
              <td><input type="number" value={i.quantidade_aceita} onChange={e => si('quantidade_aceita', e.target.value)} /></td>
              <td><input value={i.ocorrencia} onChange={e => si('ocorrencia', e.target.value)} placeholder="obrigatória se aceitar menos" /></td></tr>
          })}</tbody>
        </table></div>
        <h3>Arquivos e evidências</h3>
        <div className="form">
          <label className="span2">Imagem do comprovante (canhoto)<Arquivo onChange={v => setPod((x: any) => ({ ...x, imagem_comprovante: v }))} /></label>
          <label className="span2">Documento do recebedor<Arquivo onChange={v => setPod((x: any) => ({ ...x, documento_recebedor: v }))} /></label>
        </div>
        <h3>Assinatura do recebedor</h3>
        <Assinatura onChange={v => setPod((x: any) => ({ ...x, assinatura: v }))} />
        <p className="muted">O comprovante é selado com hash SHA-256 e assinatura HMAC do servidor; não pode ser alterado depois.</p>
        <div className="botoes"><button className="primario" onClick={async () => (await confirmar('Registrar o comprovante? Ele não poderá ser alterado.')) && registrar()}>Registrar</button></div>
      </Modal>}

      {ver && <Modal titulo={`Comprovante — ${ver.documento}`} onFechar={() => setVer(null)} largo>
        <p className={ver.verificacao.integro ? 'aviso' : 'erro'}>{ver.verificacao.integro ? 'Íntegro: conteúdo confere com o selo registrado.' : 'Conteúdo diverge do selo registrado!'}</p>
        <p>Recebido por {ver.recebedor_nome} ({ver.recebedor_documento}) em {dataHora(ver.data_efetiva)}{ver.geolocalizacao_consentida && ver.latitude != null ? ` · ${ver.latitude}, ${ver.longitude}` : ''}</p>
        <div className="tabela"><table>
          <thead><tr><th>Item</th><th className="num">Qtd entregue</th><th className="num">Qtd aceita</th><th>Ocorrência</th></tr></thead>
          <tbody>{ver.itens.map((i: any) => <tr key={i.id}><td>{i.descricao}</td><td className="num">{num(i.quantidade_entregue, 0)}</td><td className="num">{num(i.quantidade_aceita, 0)}</td><td>{i.ocorrencia ?? '—'}</td></tr>)}</tbody>
        </table></div>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          {ver.assinatura && <img src={ver.assinatura} alt="Assinatura" style={{ maxHeight: 110, border: '1px solid var(--border)' }} />}
          {ver.imagem_comprovante?.startsWith('data:image') && <img src={ver.imagem_comprovante} alt="Comprovante" style={{ maxHeight: 160 }} />}
        </div>
        <p className="muted">Hash: {ver.hash_conteudo}</p>
      </Modal>}
    </>
  )
}

// ---- Fretes e custos logísticos (ERP-0090) --------------------------------------------------------------

export function CustosFrete() {
  const aux = useAux(['transportadoras', 'ordens', 'consolidacoes', 'centros', 'naturezas'])
  const [estado, setEstado] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/custos${estado ? `?estado=${estado}` : ''}`).then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message))
  }, [estado])
  useEffect(carregar, [carregar])
  const post = async (caminho: string, body?: any, msg?: string) => {
    if (msg && !(await confirmar(msg))) return
    tentar(() => api(`${B}/custos/${sel.id}/${caminho}`, { method: 'POST', body }), setErro, carregar)
  }
  const valores = ['valor_frete', 'ad_valorem', 'pedagio', 'seguro', 'despesa_adicional'] as const
  const rotulos: Record<string, string> = { valor_frete: 'Valor do frete', ad_valorem: 'Ad valorem', pedagio: 'Pedágio', seguro: 'Seguro', despesa_adicional: 'Despesa adicional' }
  const total = form ? valores.reduce((s, k) => s + Number(form[k] || 0), 0) : 0
  const salvar = () => {
    const comum = { vencimento: form.vencimento, ...Object.fromEntries(valores.map(k => [k, Number(form[k] || 0)])), tolerancia_percentual: Number(form.tolerancia_percentual),
      justificativa_divergencia: nulo(form.justificativa_divergencia), criterio_rateio: form.criterio_rateio, centro_custo_id: form.centro_custo_id, natureza_id: form.natureza_id, documento_transporte: form.documento_transporte }
    tentar(() => form.id ? api(`${B}/custos/${form.id}`, { method: 'PUT', body: comum })
      : api(`${B}/custos`, { body: { ...comum, ordem_id: form.ordem_id, consolidacao_id: form.consolidacao_id, transportadora_id: form.transportadora_id, chave_cte: form.chave_cte, numero_cte: form.numero_cte, emissao: form.emissao } }),
    setErro, () => { setForm(null); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Fretes e custos logísticos</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ ordem_id: null, consolidacao_id: null, transportadora_id: null, chave_cte: '', numero_cte: '', emissao: hoje(), vencimento: hoje(15), valor_frete: '', ad_valorem: 0, pedagio: 0, seguro: 0, despesa_adicional: 0, tolerancia_percentual: 2, justificativa_divergencia: '', criterio_rateio: 'PESO', centro_custo_id: null, natureza_id: null, documento_transporte: null })}>Lançar CT-e</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todos</option>{['LANCADO', 'APROVADO', 'CANCELADO'].map(s => <option key={s}>{s}</option>)}</select></div>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>CT-e</th><th>Transportadora</th><th>Emissão</th><th>Vencimento</th><th className="num">Previsto</th><th className="num">Total</th><th className="num">Divergência</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => (
          <tr key={c.id} className={sel?.id === c.id ? 'selecionada' : 'clicavel'} onClick={() => setSel(c)}>
            <td>{c.numero}</td><td>{c.numero_cte}</td><td>{c.transportadora}</td><td>{dataBR(c.emissao)}</td><td>{dataBR(c.vencimento)}</td><td className="num">{brl(c.valor_previsto)}</td>
            <td className="num">{brl(c.total)}</td><td className={`num${Math.abs(c.divergencia) > c.valor_previsto * c.tolerancia_percentual / 100 ? ' alerta' : ''}`}>{brl(c.divergencia)}</td><td><Situacao s={c.estado} /></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum custo de frete.</div>}</div>
      {sel && <div className="card">
        <h3>Custo {sel.numero} — CT-e {sel.chave_cte}</h3>
        {sel.justificativa_divergencia && <p className="aviso">Divergência justificada: {sel.justificativa_divergencia}</p>}
        {sel.titulo_id && <p className="muted">Título a pagar {sel.titulo_id} gerado no Financeiro.</p>}
        <div className="botoes">
          {sel.estado === 'LANCADO' && <>
            <button onClick={() => setForm({ ...sel, justificativa_divergencia: sel.justificativa_divergencia ?? '' })}>Alterar</button>
            <button className="primario" onClick={() => post('aprovar', undefined, 'Aprovar o frete e gerar o título a pagar?')}>Aprovar</button></>}
          {sel.estado !== 'CANCELADO' && <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento'); if (m) post('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.documento_transporte && <a href={sel.documento_transporte} target="_blank" rel="noreferrer">Documento de transporte</a>}
        </div>
        <h3>Rateio entre pedidos ({sel.criterio_rateio.toLowerCase()})</h3>
        <div className="tabela"><table>
          <thead><tr><th>Pedido</th><th className="num">Base</th><th className="num">Percentual</th><th className="num">Valor</th></tr></thead>
          <tbody>{sel.rateios.map((r: any) => <tr key={r.id}><td>{r.documento ?? r.movimento_id}</td><td className="num">{num(r.base)}</td><td className="num">{num(r.percentual, 2)}%</td><td className="num">{brl(r.valor)}</td></tr>)}</tbody>
        </table></div>
      </div>}
      {form && <Modal titulo={form.id ? `Custo ${form.numero}` : 'Lançar CT-e de frete'} onFechar={() => setForm(null)} largo>
        <h3>Identificação e operação</h3>
        <div className="form">
          {!form.id && <>
            <label className="span2">Ordem de transporte<Sel itens={aux('ordens').filter(o => o.estado !== 'CANCELADA')} value={form.ordem_id} vazio="—" rotulo={ordemRotulo} onChange={v => {
              const o = aux('ordens').find(x => x.id === v); setForm({ ...form, ordem_id: v, consolidacao_id: null, transportadora_id: o?.transportadora_id ?? form.transportadora_id }) }} /></label>
            <label className="span2">ou consolidação<Sel itens={aux('consolidacoes')} value={form.consolidacao_id} vazio="—" rotulo={c => `Consolidação ${c.numero} — ${c.destino_uf}`} onChange={v => setForm({ ...form, consolidacao_id: v, ordem_id: null })} /></label>
            <label className="span2">Transportadora<Sel itens={aux('transportadoras')} value={form.transportadora_id} vazio="Selecione…" onChange={v => setForm({ ...form, transportadora_id: v })} /></label>
            <label className="span2">Chave do CT-e<input value={form.chave_cte} onChange={e => setForm({ ...form, chave_cte: e.target.value })} /></label>
            <label>Número do CT-e<input value={form.numero_cte} onChange={e => setForm({ ...form, numero_cte: e.target.value })} /></label>
            <label>Emissão<input type="date" value={form.emissao} onChange={e => setForm({ ...form, emissao: e.target.value })} /></label></>}
          <label>Vencimento<input type="date" value={form.vencimento} onChange={e => setForm({ ...form, vencimento: e.target.value })} /></label>
        </div>
        <h3>Valores e cálculos</h3>
        <div className="form">
          {valores.map(k => <label key={k}>{rotulos[k]}<input type="number" step="0.01" value={form[k]} onChange={e => setForm({ ...form, [k]: e.target.value })} /></label>)}
          <label>Total<input disabled value={brl(total)} /></label>
          <label>Tolerância (%)<input type="number" value={form.tolerancia_percentual} onChange={e => setForm({ ...form, tolerancia_percentual: e.target.value })} /></label>
          <label className="span3">Justificativa da divergência<input value={form.justificativa_divergencia} onChange={e => setForm({ ...form, justificativa_divergencia: e.target.value })} /></label>
          <label className="span2">Centro de custo<Sel itens={aux('centros')} value={form.centro_custo_id} vazio="—" onChange={v => setForm({ ...form, centro_custo_id: v })} /></label>
          <label className="span2">Natureza financeira<Sel itens={aux('naturezas')} value={form.natureza_id} vazio="—" onChange={v => setForm({ ...form, natureza_id: v })} /></label>
        </div>
        <h3>Contábil e rateios</h3>
        <div className="form"><label>Rateio entre pedidos<select value={form.criterio_rateio} onChange={e => setForm({ ...form, criterio_rateio: e.target.value })}><option>PESO</option><option>VALOR</option></select></label></div>
        <h3>Arquivos e evidências</h3>
        <div className="form"><label className="span4">Documento de transporte<Arquivo onChange={v => setForm((f: any) => ({ ...f, documento_transporte: v }))} /></label></div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Indicadores de entrega (ERP-0091) ------------------------------------------------------------------

export function IndicadoresEntrega() {
  const aux = useAux(['transportadoras'])
  const [filtro, setFiltro] = useState({ inicio: hoje(-90), fim: hoje(), transportadora_id: '', canal: '' })
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    const p = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))
    api(`${B}/indicadores?${p}`).then(x => { setErro(''); setD(x) }).catch(e => setErro(e.message))
  }, [filtro])
  const meses = d ? [...new Set<string>(d.series.map((s: any) => s.periodo))] : []
  const serie = (p: string, m: string) => d.series.find((s: any) => s.periodo === p && s.metrica === m)?.valor
  return (
    <>
      <div className="topo"><h1>Indicadores de entrega</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label className="campo">De<input type="date" value={filtro.inicio} onChange={e => setFiltro({ ...filtro, inicio: e.target.value })} /></label>
        <label className="campo">Até<input type="date" value={filtro.fim} onChange={e => setFiltro({ ...filtro, fim: e.target.value })} /></label>
        <Sel itens={aux('transportadoras')} value={filtro.transportadora_id || null} vazio="Todas as transportadoras" onChange={v => setFiltro({ ...filtro, transportadora_id: v ? String(v) : '' })} />
        <select value={filtro.canal} onChange={e => setFiltro({ ...filtro, canal: e.target.value })}><option value="">Todos os canais</option><option value="PROPRIA">Frota própria</option><option value="TERCEIROS">Transportadoras</option></select>
      </div>
      {d && <>
        <div className="cards">
          <Kpi rotulo="Entregas totais" valor={d.entregas_totais} />
          <Kpi rotulo="No prazo" valor={`${d.no_prazo} (${pct(d.percentual_no_prazo)})`} />
          <Kpi rotulo="OTIF" valor={pct(d.otif)} />
          <Kpi rotulo="Avarias" valor={d.avarias} alerta={d.avarias > 0} />
          <Kpi rotulo="Devoluções / parciais" valor={d.devolucoes} alerta={d.devolucoes > 0} />
          <Kpi rotulo="Custo por kg" valor={d.custo_por_kg == null ? '—' : brl(d.custo_por_kg)} />
        </div>
        <p className="muted">OTIF = entregas finalizadas no prazo e completas (tudo aceito) ÷ entregas finalizadas. Custo por kg = custo de frete lançado no período ÷ peso entregue.</p>
        <h3>Séries</h3>
        <div className="tabela"><table>
          <thead><tr><th>Período</th><th className="num">Entregas</th><th className="num">No prazo</th><th className="num">OTIF</th><th className="num">Custo por kg</th></tr></thead>
          <tbody>{meses.map(m => <tr key={m}><td>{m}</td><td className="num">{serie(m, 'entregas_totais')}</td><td className="num">{pct(serie(m, 'percentual_no_prazo'))}</td><td className="num">{pct(serie(m, 'otif'))}</td>
            <td className="num">{serie(m, 'custo_por_kg') == null ? '—' : brl(serie(m, 'custo_por_kg'))}</td></tr>)}</tbody>
        </table></div>
        <h3>Por transportadora</h3>
        <div className="tabela"><table>
          <thead><tr><th>Transportadora</th><th className="num">Entregas</th><th className="num">No prazo</th><th className="num">OTIF</th><th className="num">Avarias</th><th className="num">Devoluções</th><th className="num">Custo</th></tr></thead>
          <tbody>{d.por_transportadora.map((t: any) => <tr key={t.transportadora_id ?? 0}><td>{t.transportadora}</td><td className="num">{t.entregas_totais}</td><td className="num">{pct(t.percentual_no_prazo)}</td>
            <td className="num">{pct(t.otif)}</td><td className="num">{t.avarias}</td><td className="num">{t.devolucoes}</td><td className="num">{brl(t.custo_frete)}</td></tr>)}</tbody>
        </table>{d.por_transportadora.length === 0 && <div className="vazio">Sem entregas no período.</div>}</div>
      </>}
    </>
  )
}
