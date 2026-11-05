import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useLista<T = any>(caminho: string | null) {
  const [itens, setItens] = useState<T[]>([])
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => { if (caminho) api<T[]>(caminho).then(setItens).catch(e => setErro(e.message)) }, [caminho])
  useEffect(recarregar, [recarregar])
  return { itens, recarregar, erro }
}
const useContas = () => useLista<any>('/financeiro/contas').itens
const SelConta = ({ contas, value, onChange, tipo }: { contas: any[]; value: any; onChange: (v: number) => void; tipo?: string }) => (
  <select value={value ?? ''} onChange={e => onChange(Number(e.target.value))}>
    <option value="">Conta…</option>{contas.filter(c => !tipo || c.tipo === tipo).map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select>
)
const num = (v: any) => (v === '' || v == null ? null : Number(v))
const Kpi = ({ r, v, alerta = false, moeda = true }: { r: string; v: any; alerta?: boolean; moeda?: boolean }) =>
  <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{moeda ? brl(v) : String(v)}</div></div>

// ---- posição intradia e fluxo projetado ----------------------------------------------------------

export function Posicao() {
  const [data, setData] = useState(hoje())
  const [p, setP] = useState<any | null>(null)
  const [ate, setAte] = useState(hoje(60))
  const [pedidos, setPedidos] = useState(true)
  const [f, setF] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/tesouraria/intradia?data=${data}`).then(setP).catch(e => setErro(e.message)) }, [data])
  useEffect(() => { api(`/tesouraria/fluxo-projetado?de=${hoje()}&ate=${ate}&pedidos=${pedidos}`).then(setF).catch(e => setErro(e.message)) }, [ate, pedidos])
  return (
    <>
      <div className="topo"><h1>Tesouraria — posição</h1><input type="date" value={data} onChange={e => setData(e.target.value)} /></div>
      {erro && <div className="erro">{erro}</div>}
      {p && <>
        <div className="cards">
          <Kpi r="Saldo inicial" v={p.total.saldo_inicial} /><Kpi r="Saldo agora" v={p.total.saldo_atual} />
          <Kpi r="Entradas previstas" v={p.total.entradas_previstas} /><Kpi r="Saídas previstas" v={p.total.saidas_previstas} />
          <Kpi r="Saldo projetado do dia" v={p.total.saldo_projetado} alerta={p.total.saldo_projetado < 0} />
          <Kpi r="Contas em alerta" v={p.contas_em_alerta} moeda={false} alerta={p.contas_em_alerta > 0} />
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Conta</th><th className="num">Inicial</th><th className="num">Entrou</th><th className="num">Saiu</th><th className="num">Agora</th><th className="num">A entrar</th><th className="num">A sair</th><th className="num">Projetado</th></tr></thead>
          <tbody>{p.contas.map((c: any) => <tr key={c.conta_id} className={c.alerta ? 'alerta' : ''}><td>{c.conta}</td><td className="num">{brl(c.saldo_inicial)}</td>
            <td className="num">{brl(c.entradas_realizadas)}</td><td className="num">{brl(c.saidas_realizadas)}</td><td className="num">{brl(c.saldo_atual)}</td>
            <td className="num">{brl(c.entradas_previstas)}</td><td className="num">{brl(c.saidas_previstas)}</td><td className="num"><strong>{brl(c.saldo_projetado)}</strong></td></tr>)}</tbody>
        </table></div>
        {(p.previstos_sem_conta.entradas > 0 || p.previstos_sem_conta.saidas > 0) && <p className="muted">Previstos sem conta definida: entradas {brl(p.previstos_sem_conta.entradas)}, saídas {brl(p.previstos_sem_conta.saidas)}.</p>}
      </>}
      <div className="topo" style={{ marginTop: 16 }}><h2>Fluxo projetado</h2>
        <div className="botoes" style={{ marginTop: 0 }}>até <input type="date" value={ate} onChange={e => setAte(e.target.value)} />
          <label className="check"><input type="checkbox" checked={pedidos} onChange={e => setPedidos(e.target.checked)} /> incluir pedidos não faturados</label></div></div>
      {f && <>
        <div className="cards"><Kpi r="Saldo final" v={f.saldo_final} alerta={f.saldo_final < 0} /><Kpi r="Menor saldo no período" v={f.menor_saldo} alerta={f.menor_saldo < 0} /></div>
        <div className="tabela"><table>
          <thead><tr><th>Data</th><th className="num">Entradas</th><th className="num">Saídas</th><th className="num">Saldo</th><th>Origem</th></tr></thead>
          <tbody>{f.dias.map((d: any) => <tr key={d.data} className={d.saldo < 0 ? 'alerta' : ''}><td>{dataBR(d.data)}</td><td className="num">{brl(d.entradas)}</td><td className="num">{brl(d.saidas)}</td>
            <td className="num">{brl(d.saldo)}</td><td className="muted">{Object.entries(d.origens).map(([k, v]: any) => `${k.toLowerCase().replace('_', ' ')} ${brl(v)}`).join(' · ')}</td></tr>)}</tbody>
        </table>{f.dias.length === 0 && <div className="vazio">Nada previsto.</div>}</div>
      </>}
    </>
  )
}

// ---- aplicações -----------------------------------------------------------------------------------

export function Aplicacoes() {
  const contas = useContas()
  const { itens, recarregar, erro: e1 } = useLista('/tesouraria/aplicacoes')
  const [nova, setNova] = useState<any | null>(null)
  const [movs, setMovs] = useState<any | null>(null)
  const [resg, setResg] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  return (
    <>
      <div className="topo"><h1>Aplicações financeiras</h1>
        <button className="primario" onClick={() => setNova({ conta_origem_id: null, conta_aplicacao_id: null, produto: 'CDB', descricao: '', indexador: 'CDI', percentual_indexador: 100, taxa_pre_anual: 0, isento_ir: false, data_aplicacao: hoje(), vencimento: '', liquidez_diaria: true, valor_aplicado: '' })}>Nova aplicação</button></div>
      {(erro || e1) && <div className="erro">{erro || e1}</div>}
      <p className="muted">Rendimento mensal pelo índice (cadastre CDI/IPCA em Tesouraria → Índices). No resgate: IOF regressivo antes de 30 dias e IR regressivo
        (22,5% a 15%) sobre o rendimento, salvo LCI/LCA isentas. Aplicação dada em garantia não é resgatada.</p>
      <div className="tabela"><table>
        <thead><tr><th>Aplicação</th><th>Produto</th><th>Indexador</th><th>Aplicada em</th><th>Vencimento</th><th className="num">Aplicado</th><th className="num">Saldo bruto</th><th className="num">Líquido hoje</th><th>Situação</th><th></th></tr></thead>
        <tbody>{itens.map((a: any) => <tr key={a.id}><td>{a.descricao}</td><td>{a.produto}{a.isento_ir && ' (isento)'}</td>
          <td>{a.indexador === 'PRE' ? `${a.taxa_pre_anual}% a.a.` : `${a.percentual_indexador}% ${a.indexador}`}</td><td>{dataBR(a.data_aplicacao)}</td><td>{dataBR(a.vencimento)}</td>
          <td className="num">{brl(a.valor_aplicado)}</td><td className="num">{brl(a.saldo_bruto)}</td><td className="num">{a.simulacao_hoje ? brl(a.simulacao_hoje.valor_liquido) : '—'}</td><td>{a.estado}</td>
          <td className="acoes">{a.estado === 'ATIVA' && <>
            <button className="pequeno" onClick={async () => { const c = await pedirTexto('Competência do rendimento (AAAA-MM):', hoje().slice(0, 7)); if (c) tentar(() => api(`/tesouraria/aplicacoes/${a.id}/rendimento?competencia=${c}`, { method: 'POST' }), setErro, recarregar) }}>Rendimento</button>
            <button className="pequeno primario" onClick={() => setResg({ ap: a, valor: '', data: hoje(), sim: null })}>Resgatar</button></>}
            <button className="pequeno" onClick={() => tentar(async () => setMovs({ ap: a, linhas: await api(`/tesouraria/aplicacoes/${a.id}/movimentos`) }), setErro)}>Extrato</button></td></tr>)}</tbody>
      </table>{itens.length === 0 && <div className="vazio">Nenhuma aplicação.</div>}</div>

      {nova && <Modal titulo="Nova aplicação" onFechar={() => setNova(null)} largo>
        <div className="form">
          <label className="span2">Sai da conta<SelConta contas={contas} value={nova.conta_origem_id} onChange={v => setNova({ ...nova, conta_origem_id: v })} /></label>
          <label className="span2">Conta da aplicação (tipo APLICACAO)<SelConta contas={contas} tipo="APLICACAO" value={nova.conta_aplicacao_id} onChange={v => setNova({ ...nova, conta_aplicacao_id: v })} /></label>
          <label>Produto<select value={nova.produto} onChange={e => setNova({ ...nova, produto: e.target.value })}>{['CDB', 'LCI', 'LCA', 'FUNDO', 'TESOURO', 'POUPANCA', 'COMPROMISSADA', 'DEBENTURE'].map(p => <option key={p}>{p}</option>)}</select></label>
          <label className="span3">Descrição<input value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
          <label>Indexador<select value={nova.indexador} onChange={e => setNova({ ...nova, indexador: e.target.value })}>{['CDI', 'SELIC', 'IPCA', 'PRE', 'POUPANCA'].map(p => <option key={p}>{p}</option>)}</select></label>
          <label>% do indexador<input type="number" value={nova.percentual_indexador} onChange={e => setNova({ ...nova, percentual_indexador: e.target.value })} /></label>
          <label>Taxa/spread % a.a.<input type="number" value={nova.taxa_pre_anual} onChange={e => setNova({ ...nova, taxa_pre_anual: e.target.value })} /></label>
          <label>Valor<input type="number" step="0.01" value={nova.valor_aplicado} onChange={e => setNova({ ...nova, valor_aplicado: e.target.value })} /></label>
          <label>Data<input type="date" value={nova.data_aplicacao} onChange={e => setNova({ ...nova, data_aplicacao: e.target.value })} /></label>
          <label>Vencimento<input type="date" value={nova.vencimento} onChange={e => setNova({ ...nova, vencimento: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={nova.isento_ir} onChange={e => setNova({ ...nova, isento_ir: e.target.checked })} /> Isento de IR</label>
          <label className="check"><input type="checkbox" checked={nova.liquidez_diaria} onChange={e => setNova({ ...nova, liquidez_diaria: e.target.checked })} /> Liquidez diária</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/tesouraria/aplicacoes', { body: {
          ...nova, percentual_indexador: Number(nova.percentual_indexador), taxa_pre_anual: Number(nova.taxa_pre_anual), valor_aplicado: Number(nova.valor_aplicado), vencimento: nova.vencimento || null } }), setErro, () => { setNova(null); recarregar() })}>Aplicar</button></div>
      </Modal>}

      {resg && <Modal estreito titulo={`Resgatar ${resg.ap.descricao}`} onFechar={() => setResg(null)}>
        <div className="form">
          <label>Valor bruto (vazio = total)<input type="number" value={resg.valor} onChange={e => setResg({ ...resg, valor: e.target.value, sim: null })} /></label>
          <label>Data<input type="date" value={resg.data} onChange={e => setResg({ ...resg, data: e.target.value, sim: null })} /></label>
        </div>
        {resg.sim && <p>Principal {brl(resg.sim.principal)} · rendimento {brl(resg.sim.rendimento)} · IOF {brl(resg.sim.iof)} ({resg.sim.aliquota_iof}%) · IR {brl(resg.sim.ir)} ({resg.sim.aliquota_ir}%) · <strong>líquido {brl(resg.sim.valor_liquido)}</strong> ({resg.sim.dias} dias)</p>}
        <div className="botoes">
          <button onClick={() => tentar(async () => setResg({ ...resg, sim: await api(`/tesouraria/aplicacoes/${resg.ap.id}/simular-resgate?data=${resg.data}${resg.valor ? `&valor=${resg.valor}` : ''}`) }), setErro)}>Simular</button>
          <button className="primario" onClick={() => tentar(() => api(`/tesouraria/aplicacoes/${resg.ap.id}/resgatar`, { body: { data: resg.data, valor: num(resg.valor) } }), setErro, () => { setResg(null); recarregar() })}>Resgatar</button></div>
      </Modal>}

      {movs && <Modal titulo={`Extrato — ${movs.ap.descricao}`} onFechar={() => setMovs(null)}>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th className="num">Valor</th><th>Detalhe</th></tr></thead>
          <tbody>{movs.linhas.map((m: any) => <tr key={m.id}><td>{dataBR(m.data)}</td><td>{m.tipo}</td><td className="num">{brl(m.valor)}</td><td>{m.detalhe}</td></tr>)}</tbody></table></div>
      </Modal>}
    </>
  )
}

// ---- câmbio --------------------------------------------------------------------------------------

export function Cambio() {
  const contas = useContas()
  const titulos = useLista('/tesouraria/cambio/titulos')
  const contratos = useLista('/tesouraria/cambio/contratos')
  const [vinc, setVinc] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const recarregar = () => { titulos.recarregar(); contratos.recarregar() }
  return (
    <>
      <div className="topo"><h1>Câmbio e variação cambial</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setVinc({ titulo_id: '', moeda: 'USD', valor_moeda: '', taxa: '' })}>Título em moeda estrangeira</button>
          <button onClick={async () => { const d = await pedirTexto('Ajustar pela PTAX de (AAAA-MM-DD):', hoje()); if (d) tentar(async () => { const r: any = await api('/tesouraria/cambio/ajuste-mensal', { body: { data: d } }); setMsg(`${r.ajustados} título(s) ajustado(s). ${r.erros.join(' ')}`) }, setErro, recarregar) }}>Ajuste do mês</button>
          <button className="primario" onClick={() => setNovo({ numero: '', tipo: 'IMPORTACAO', titulo_id: '', conta_bancaria_id: null, moeda: 'USD', valor_moeda: '', taxa: '', data_contratacao: hoje(), data_liquidacao_prevista: hoje(2), iof: 0, tarifa: 0 })}>Novo contrato</button></div></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">O título em moeda estrangeira guarda o valor na moeda; o saldo em reais é ajustado pela cotação (variação ativa ou passiva na contabilidade).
        A liquidação pelo contrato ajusta pela taxa contratada e baixa o título.</p>
      <h2>Títulos em moeda estrangeira</h2>
      <div className="tabela"><table><thead><tr><th>Título</th><th>Parceiro</th><th>Vencimento</th><th className="num">Saldo na moeda</th><th className="num">Taxa emissão</th><th className="num">Taxa atual</th><th className="num">Saldo em reais</th><th className="num">Variação</th></tr></thead>
        <tbody>{titulos.itens.map((t: any) => <tr key={t.titulo_id}><td>{t.tipo} {t.documento}</td><td>{t.parceiro}</td><td>{dataBR(t.vencimento)}</td><td className="num">{t.moeda} {Number(t.saldo_moeda).toFixed(2)}</td>
          <td className="num">{Number(t.taxa_emissao).toFixed(4)}</td><td className="num">{Number(t.taxa_atual).toFixed(4)}</td><td className="num">{brl(t.saldo_reais)}</td><td className="num">{brl(t.variacao_acumulada)}</td></tr>)}</tbody></table>
        {titulos.itens.length === 0 && <div className="vazio">Nenhum título em moeda estrangeira.</div>}</div>
      <h2>Contratos de câmbio</h2>
      <div className="tabela"><table><thead><tr><th>Contrato</th><th>Tipo</th><th className="num">Valor</th><th className="num">Taxa</th><th className="num">Em reais</th><th>Liquidação</th><th>Situação</th><th></th></tr></thead>
        <tbody>{contratos.itens.map((c: any) => <tr key={c.id}><td>{c.numero}</td><td>{c.tipo}</td><td className="num">{c.moeda} {c.valor_moeda}</td><td className="num">{Number(c.taxa).toFixed(4)}</td><td className="num">{brl(c.valor_reais)}</td>
          <td>{dataBR(c.data_liquidacao ?? c.data_liquidacao_prevista)}</td><td>{c.estado}</td>
          <td className="acoes">{c.estado === 'ABERTO' && <>
            <button className="pequeno primario" onClick={async () => { const d = await pedirTexto('Data da liquidação:', hoje()); if (d) tentar(() => api(`/tesouraria/cambio/contratos/${c.id}/liquidar`, { body: { data: d } }), setErro, recarregar) }}>Liquidar</button>
            <button className="pequeno" onClick={() => tentar(() => api(`/tesouraria/cambio/contratos/${c.id}/cancelar`, { method: 'POST' }), setErro, recarregar)}>Cancelar</button></>}</td></tr>)}</tbody></table></div>

      {vinc && <Modal estreito titulo="Título em moeda estrangeira" onFechar={() => setVinc(null)}>
        <div className="form">
          <label>Id do título<input type="number" value={vinc.titulo_id} onChange={e => setVinc({ ...vinc, titulo_id: e.target.value })} /></label>
          <label>Moeda<input value={vinc.moeda} maxLength={3} onChange={e => setVinc({ ...vinc, moeda: e.target.value.toUpperCase() })} /></label>
          <label>Valor na moeda<input type="number" value={vinc.valor_moeda} onChange={e => setVinc({ ...vinc, valor_moeda: e.target.value })} /></label>
          <label>Taxa da emissão<input type="number" step="0.0001" value={vinc.taxa} onChange={e => setVinc({ ...vinc, taxa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/tesouraria/titulos/${vinc.titulo_id}/moeda`, { body: { moeda: vinc.moeda, valor_moeda: Number(vinc.valor_moeda), taxa: Number(vinc.taxa) } }), setErro, () => { setVinc(null); recarregar() })}>Vincular</button></div>
      </Modal>}

      {novo && <Modal titulo="Novo contrato de câmbio" onFechar={() => setNovo(null)} largo>
        <div className="form">
          <label>Número<input value={novo.numero} onChange={e => setNovo({ ...novo, numero: e.target.value })} /></label>
          <label>Tipo<select value={novo.tipo} onChange={e => setNovo({ ...novo, tipo: e.target.value })}><option>IMPORTACAO</option><option>EXPORTACAO</option><option>FINANCEIRO</option></select></label>
          <label>Título (id)<input type="number" value={novo.titulo_id} onChange={e => setNovo({ ...novo, titulo_id: e.target.value })} /></label>
          <label>Conta<SelConta contas={contas} value={novo.conta_bancaria_id} onChange={v => setNovo({ ...novo, conta_bancaria_id: v })} /></label>
          <label>Moeda<input value={novo.moeda} maxLength={3} onChange={e => setNovo({ ...novo, moeda: e.target.value.toUpperCase() })} /></label>
          <label>Valor na moeda<input type="number" value={novo.valor_moeda} onChange={e => setNovo({ ...novo, valor_moeda: e.target.value })} /></label>
          <label>Taxa contratada<input type="number" step="0.0001" value={novo.taxa} onChange={e => setNovo({ ...novo, taxa: e.target.value })} /></label>
          <label>Contratação<input type="date" value={novo.data_contratacao} onChange={e => setNovo({ ...novo, data_contratacao: e.target.value })} /></label>
          <label>Liquidação prevista<input type="date" value={novo.data_liquidacao_prevista} onChange={e => setNovo({ ...novo, data_liquidacao_prevista: e.target.value })} /></label>
          <label>IOF<input type="number" value={novo.iof} onChange={e => setNovo({ ...novo, iof: e.target.value })} /></label>
          <label>Tarifa<input type="number" value={novo.tarifa} onChange={e => setNovo({ ...novo, tarifa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/tesouraria/cambio/contratos', { body: {
          ...novo, titulo_id: num(novo.titulo_id), valor_moeda: Number(novo.valor_moeda), taxa: Number(novo.taxa), iof: Number(novo.iof), tarifa: Number(novo.tarifa) } }), setErro, () => { setNovo(null); recarregar() })}>Criar</button></div>
      </Modal>}
    </>
  )
}

// ---- recebíveis ---------------------------------------------------------------------------------

export function Recebiveis() {
  const contas = useContas()
  const ops = useLista('/tesouraria/recebiveis')
  const [titulos, setTitulos] = useState<any[]>([])
  const [form, setForm] = useState<any>({ tipo: 'ANTECIPACAO', contraparte_id: '', conta_bancaria_id: null, data: hoje(), taxa_mensal: 1.5, tarifas: 0, coobrigacao: false, titulos: [] as number[] })
  const [sim, setSim] = useState<any | null>(null)
  const [parceiros, setParceiros] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => {
    api<any[]>('/financeiro/titulos?tipo=RECEBER&status=PENDENTE').then(setTitulos).catch(() => undefined)
    api<any[]>('/cadastros/parceiros?eh_fornecedor=true').then(setParceiros).catch(() => undefined)
  }, [])
  const corpo = () => ({ ...form, contraparte_id: Number(form.contraparte_id), taxa_mensal: Number(form.taxa_mensal), tarifas: Number(form.tarifas) })
  return (
    <>
      <div className="topo"><h1>Cessão e antecipação de recebíveis</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Cessão: os títulos saem da carteira (baixa por substituição) e o deságio é despesa. Antecipação (desconto): os títulos ficam e nasce a dívida
        com o banco pelo valor de face; quando o cliente paga o banco, os dois se compensam. Com coobrigação, o título cedido não pago é recomprado.</p>
      <div className="card form">
        <label>Operação<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}><option value="ANTECIPACAO">Antecipação</option><option value="CESSAO">Cessão</option></select></label>
        <label className="span2">Banco/FIDC<select value={form.contraparte_id} onChange={e => setForm({ ...form, contraparte_id: e.target.value })}><option value="">—</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label>Conta de crédito<SelConta contas={contas} value={form.conta_bancaria_id} onChange={v => setForm({ ...form, conta_bancaria_id: v })} /></label>
        <label>Data<input type="date" value={form.data} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
        <label>Taxa % a.m.<input type="number" step="0.01" value={form.taxa_mensal} onChange={e => setForm({ ...form, taxa_mensal: e.target.value })} /></label>
        <label>Tarifas<input type="number" value={form.tarifas} onChange={e => setForm({ ...form, tarifas: e.target.value })} /></label>
        {form.tipo === 'CESSAO' && <label className="check"><input type="checkbox" checked={form.coobrigacao} onChange={e => setForm({ ...form, coobrigacao: e.target.checked })} /> Com coobrigação</label>}
        <div className="span4 tabela" style={{ maxHeight: 220, overflow: 'auto' }}><table><tbody>{titulos.map(t => <tr key={t.id}>
          <td><input type="checkbox" checked={form.titulos.includes(t.id)} onChange={e => setForm({ ...form, titulos: e.target.checked ? [...form.titulos, t.id] : form.titulos.filter((x: number) => x !== t.id) })} /></td>
          <td>{t.prefixo}{t.numero}/{t.parcela}</td><td>{t.parceiro_nome}</td><td>{dataBR(t.vencimento)}</td><td className="num">{brl(t.saldo)}</td></tr>)}</tbody></table></div>
        {sim && <div className="span4">Face {brl(sim.valor_face)} · deságio {brl(sim.desagio)} · tarifas {brl(sim.tarifas)} · <strong>líquido {brl(sim.valor_liquido)}</strong> · custo efetivo {sim.custo_efetivo_mensal?.toFixed(2)}%</div>}
        <div className="span4 botoes">
          <button onClick={() => tentar(async () => setSim(await api('/tesouraria/recebiveis/simular', { body: corpo() })), setErro)}>Simular</button>
          <button className="primario" onClick={() => tentar(() => api('/tesouraria/recebiveis', { body: corpo() }), setErro, () => { setSim(null); setForm({ ...form, titulos: [] }); ops.recarregar() })}>Contratar</button></div>
      </div>
      <h2>Operações</h2>
      <div className="tabela"><table><thead><tr><th>#</th><th>Tipo</th><th>Data</th><th className="num">Face</th><th className="num">Líquido</th><th>Situação</th><th>Títulos</th></tr></thead>
        <tbody>{ops.itens.map((o: any) => <tr key={o.id}><td>{o.id}</td><td>{o.tipo}{o.coobrigacao && ' (coobrigação)'}</td><td>{dataBR(o.data)}</td><td className="num">{brl(o.valor_face)}</td><td className="num">{brl(o.valor_liquido)}</td><td>{o.estado}</td>
          <td>{o.itens.map((i: any) => <div key={i.id}>{i.documento} {brl(i.valor_face)} · {i.estado}{' '}
            {i.estado === 'CEDIDO' && o.tipo === 'ANTECIPACAO' && <button className="pequeno" onClick={() => tentar(() => api(`/tesouraria/recebiveis/itens/${i.id}/liquidar`, { body: { data: hoje() } }), setErro, ops.recarregar)}>Cliente pagou o banco</button>}
            {i.estado === 'CEDIDO' && o.tipo === 'CESSAO' && o.coobrigacao && <button className="pequeno" onClick={() => tentar(() => api(`/tesouraria/recebiveis/itens/${i.id}/recomprar`, { body: { data: hoje() } }), setErro, ops.recarregar)}>Recomprar</button>}
          </div>)}</td></tr>)}</tbody></table></div>
    </>
  )
}

// ---- intercompany e pooling ----------------------------------------------------------------------

export function Intercompany() {
  const contas = useContas()
  const pooling = useLista('/tesouraria/pooling')
  const pagos = useLista('/tesouraria/intercompany')
  const [pag, setPag] = useState<any | null>(null)
  const [regra, setRegra] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  return (
    <>
      <div className="topo"><h1>Intercompany e cash pooling</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setPag({ conta_bancaria_id: null, titulo_id: '', valor: '', data: hoje() })}>Pagar conta de outra coligada</button>
          <button className="primario" onClick={() => setRegra({ descricao: '', conta_master_id: null, participantes: [{ conta_id: null, saldo_alvo: 0 }] })}>Nova regra de pooling</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Quando uma coligada paga a conta de outra, o fornecedor da devedora é quitado e nasce o mútuo (a receber na pagadora, a pagar na devedora).
        O pooling concentra o excedente de cada conta acima do saldo-alvo na conta master e cobre as que ficaram abaixo; entre coligadas diferentes, por mútuo.</p>
      <h2>Regras de pooling</h2>
      <div className="tabela"><table><thead><tr><th>Regra</th><th>Master</th><th>Participantes</th><th>Últimas execuções</th><th></th></tr></thead>
        <tbody>{pooling.itens.map((r: any) => <tr key={r.id}><td>{r.descricao}</td><td>{contas.find(c => c.id === r.conta_master_id)?.descricao}</td>
          <td>{r.participantes.map((p: any) => `${contas.find(c => c.id === p.conta_id)?.descricao} (alvo ${brl(p.saldo_alvo)})`).join(' · ')}</td>
          <td>{r.execucoes.slice(0, 3).map((e: any) => <div key={e.id}>{dataBR(e.data)}: concentrou {brl(e.total_concentrado)}, cobriu {brl(e.total_coberto)}</div>)}</td>
          <td className="acoes"><button className="pequeno primario" onClick={() => tentar(() => api(`/tesouraria/pooling/${r.id}/executar?data=${hoje()}`, { method: 'POST' }), setErro, pooling.recarregar)}>Executar hoje</button></td></tr>)}</tbody></table>
        {pooling.itens.length === 0 && <div className="vazio">Nenhuma regra.</div>}</div>
      <h2>Pagamentos entre coligadas</h2>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Título pago</th><th className="num">Valor</th><th>Mútuo a receber</th><th>Mútuo a pagar (devedora)</th></tr></thead>
        <tbody>{pagos.itens.map((o: any) => <tr key={o.id}><td>{dataBR(o.data)}</td><td>#{o.titulo_id}</td><td className="num">{brl(o.valor)}</td><td>#{o.titulo_receber_id}</td><td>#{o.titulo_pagar_id}</td></tr>)}</tbody></table></div>

      {pag && <Modal estreito titulo="Pagar conta de outra coligada" onFechar={() => setPag(null)}>
        <div className="form">
          <label className="span2">Conta (desta coligada)<SelConta contas={contas} value={pag.conta_bancaria_id} onChange={v => setPag({ ...pag, conta_bancaria_id: v })} /></label>
          <label>Título a pagar (id)<input type="number" value={pag.titulo_id} onChange={e => setPag({ ...pag, titulo_id: e.target.value })} /></label>
          <label>Valor (vazio = saldo)<input type="number" value={pag.valor} onChange={e => setPag({ ...pag, valor: e.target.value })} /></label>
          <label>Data<input type="date" value={pag.data} onChange={e => setPag({ ...pag, data: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/tesouraria/intercompany/pagar', { body: { ...pag, titulo_id: Number(pag.titulo_id), valor: num(pag.valor) } }), setErro, () => { setPag(null); pagos.recarregar() })}>Pagar</button></div>
      </Modal>}

      {regra && <Modal titulo="Regra de cash pooling" onFechar={() => setRegra(null)}>
        <div className="form">
          <label className="span2">Descrição<input value={regra.descricao} onChange={e => setRegra({ ...regra, descricao: e.target.value })} /></label>
          <label className="span2">Conta master<SelConta contas={contas} value={regra.conta_master_id} onChange={v => setRegra({ ...regra, conta_master_id: v })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th>Conta participante</th><th className="num">Saldo-alvo</th><th></th></tr></thead>
          <tbody>{regra.participantes.map((p: any, i: number) => <tr key={i}>
            <td><SelConta contas={contas} value={p.conta_id} onChange={v => setRegra({ ...regra, participantes: regra.participantes.map((x: any, j: number) => j === i ? { ...x, conta_id: v } : x) })} /></td>
            <td className="num"><input type="number" value={p.saldo_alvo} onChange={e => setRegra({ ...regra, participantes: regra.participantes.map((x: any, j: number) => j === i ? { ...x, saldo_alvo: e.target.value } : x) })} /></td>
            <td><button className="pequeno" onClick={() => setRegra({ ...regra, participantes: regra.participantes.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setRegra({ ...regra, participantes: [...regra.participantes, { conta_id: null, saldo_alvo: 0 }] })}>Adicionar conta</button>
          <button className="primario" onClick={() => tentar(() => api('/tesouraria/pooling', { body: { ...regra, participantes: regra.participantes.map((p: any) => ({ conta_id: p.conta_id, saldo_alvo: Number(p.saldo_alvo) })) } }), setErro, () => { setRegra(null); pooling.recarregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- garantias ---------------------------------------------------------------------------------

export function Garantias() {
  const { itens, recarregar, erro: e1 } = useLista('/tesouraria/garantias')
  const vencendo = useLista('/tesouraria/garantias/vencendo').itens
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const vazio = { sentido: 'PRESTADA', tipo: 'FIANCA', descricao: '', valor: '', parceiro_id: null, emprestimo_id: '', aplicacao_id: '', contrato: '', inicio: hoje(), vencimento: '', custo_anual: '', estado: 'ATIVA', observacao: '' }
  const salvar = () => tentar(() => {
    const b: any = { ...form, valor: Number(form.valor), emprestimo_id: num(form.emprestimo_id), aplicacao_id: num(form.aplicacao_id), custo_anual: num(form.custo_anual),
      vencimento: form.vencimento || null, contrato: form.contrato || null, observacao: form.observacao || null }
    delete b.id; delete b.coligada_id; delete b.criado_em; delete b.atualizado_em
    return api(form.id ? `/tesouraria/garantias/${form.id}` : '/tesouraria/garantias', { method: form.id ? 'PUT' : 'POST', body: b })
  }, setErro, () => { setForm(null); recarregar() })
  return (
    <>
      <div className="topo"><h1>Garantias</h1><button className="primario" onClick={() => setForm({ ...vazio })}>Nova garantia</button></div>
      {(erro || e1) && <div className="erro">{erro || e1}</div>}
      {vencendo.length > 0 && <div className="aviso">{vencendo.length} garantia(s) vencendo em 30 dias.</div>}
      <div className="tabela"><table><thead><tr><th>Sentido</th><th>Tipo</th><th>Descrição</th><th className="num">Valor</th><th>Vínculo</th><th>Vigência</th><th>Situação</th><th></th></tr></thead>
        <tbody>{itens.map((g: any) => <tr key={g.id}><td>{g.sentido}</td><td>{g.tipo}</td><td>{g.descricao}</td><td className="num">{brl(g.valor)}</td>
          <td>{g.emprestimo_id ? `empréstimo #${g.emprestimo_id}` : g.aplicacao_id ? `aplicação #${g.aplicacao_id}` : g.contrato ?? '—'}</td>
          <td>{dataBR(g.inicio)} a {g.vencimento ? dataBR(g.vencimento) : 'indeterminado'}</td><td>{g.estado}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm(Object.fromEntries(Object.entries(g).map(([k, v]) => [k, v ?? ''])))}>Editar</button></td></tr>)}</tbody></table>
        {itens.length === 0 && <div className="vazio">Nenhuma garantia.</div>}</div>
      {form && <Modal titulo={form.id ? 'Garantia' : 'Nova garantia'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Sentido<select value={form.sentido} onChange={e => setForm({ ...form, sentido: e.target.value })}><option value="PRESTADA">Prestada</option><option value="RECEBIDA">Recebida</option></select></label>
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{['FIANCA', 'AVAL', 'ALIENACAO', 'HIPOTECA', 'CAUCAO', 'SEGURO_GARANTIA', 'CDB_VINCULADO', 'CARTA_FIANCA', 'PENHOR'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Valor<input type="number" value={form.valor} onChange={e => setForm({ ...form, valor: e.target.value })} /></label>
          <label>Empréstimo (id)<input type="number" value={form.emprestimo_id} onChange={e => setForm({ ...form, emprestimo_id: e.target.value })} /></label>
          <label>Aplicação (id)<input type="number" value={form.aplicacao_id} onChange={e => setForm({ ...form, aplicacao_id: e.target.value })} /></label>
          <label>Contrato<input value={form.contrato} onChange={e => setForm({ ...form, contrato: e.target.value })} /></label>
          <label>Início<input type="date" value={form.inicio} onChange={e => setForm({ ...form, inicio: e.target.value })} /></label>
          <label>Vencimento<input type="date" value={form.vencimento} onChange={e => setForm({ ...form, vencimento: e.target.value })} /></label>
          <label>Custo % a.a.<input type="number" value={form.custo_anual} onChange={e => setForm({ ...form, custo_anual: e.target.value })} /></label>
          <label>Situação<select value={form.estado} onChange={e => setForm({ ...form, estado: e.target.value })}><option>ATIVA</option><option>LIBERADA</option><option>EXECUTADA</option></select></label>
          <label className="span4">Observação<textarea value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- fechamentos ---------------------------------------------------------------------------------

export function Fechamentos() {
  const contas = useContas()
  const fech = useLista('/tesouraria/fechamentos')
  const [data, setData] = useState(hoje(-1))
  const [ck, setCk] = useState<any | null>(null)
  const [just, setJust] = useState('')
  const [conta, setConta] = useState<number | null>(null)
  const [dia, setDia] = useState(hoje(-1))
  const [pend, setPend] = useState<any | null>(null)
  const [contado, setContado] = useState('')
  const [justDia, setJustDia] = useState('')
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/tesouraria/fechamento/checklist?data_ate=${data}`).then(setCk).catch(e => setErro(e.message)) }, [data])
  useEffect(() => { if (conta) api(`/tesouraria/fechamento-diario/${conta}/pendencias?data=${dia}`).then(setPend).catch(e => setErro(e.message)) }, [conta, dia])
  return (
    <>
      <div className="topo"><h1>Fechamento financeiro</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <h2>Fechamento diário por conta</h2>
      <div className="filtros">
        <label className="campo">Conta<SelConta contas={contas} value={conta} onChange={setConta} /></label>
        <label className="campo">Dia<input type="date" value={dia} onChange={e => setDia(e.target.value)} /></label>
      </div>
      {pend && <div className="card">
        Saldo do sistema {brl(pend.saldo_sistema)} · não compensados {pend.movimentos_nao_compensados.length} · extrato sem conciliar {pend.linhas_extrato_pendentes} · fechada até {dataBR(pend.fechada_ate) || '—'}
        <div className="form" style={{ marginTop: 8 }}>
          <label>Saldo contado / do extrato<input type="number" value={contado} onChange={e => setContado(e.target.value)} /></label>
          <label className="span3">Justificativa (se houver pendência ou diferença)<input value={justDia} onChange={e => setJustDia(e.target.value)} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/tesouraria/fechamento-diario/${conta}`, { body: { data: dia, saldo_informado: num(contado), justificativa: justDia || null } }), setErro, () => { setContado(''); setJustDia(''); setDia(hoje()) })}>Fechar o dia</button></div>
      </div>}
      <h2>Fechamento do período</h2>
      <div className="filtros"><label className="campo">Fechar até<input type="date" value={data} onChange={e => setData(e.target.value)} /></label>
        {ck?.fechado_ate && <span>Fechado até {dataBR(ck.fechado_ate)}</span>}</div>
      {ck && <div className="tabela"><table><thead><tr><th>Verificação</th><th className="num">Pendências</th><th>Bloqueia</th></tr></thead>
        <tbody>{ck.itens.map((i: any) => <tr key={i.item} className={i.quantidade && i.bloqueante ? 'alerta' : ''}><td>{i.item}</td><td className="num">{i.quantidade}</td><td>{i.bloqueante ? 'sim' : 'não'}</td></tr>)}</tbody></table></div>}
      <div className="form"><label className="span3">Justificativa<input value={just} onChange={e => setJust(e.target.value)} /></label>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/tesouraria/fechamentos', { body: { data_ate: data, justificativa: just || null } }), setErro, () => { setJust(''); fech.recarregar() })}>Fechar período</button></div></div>
      <div className="tabela"><table><thead><tr><th>Até</th><th>Situação</th><th>Fechado em</th><th>Justificativa</th><th></th></tr></thead>
        <tbody>{fech.itens.map((f: any) => <tr key={f.id}><td>{dataBR(f.data_ate)}</td><td>{f.estado}</td><td>{dataBR(f.fechado_em)}</td><td>{f.justificativa}{f.motivo_reabertura && ` · reaberto: ${f.motivo_reabertura}`}</td>
          <td className="acoes">{f.estado === 'FECHADO' && <button className="pequeno" onClick={async () => { const m = await pedirTexto('Motivo da reabertura:'); if (m) tentar(() => api(`/tesouraria/fechamentos/${f.id}/reabrir`, { body: { motivo: m } }), setErro, fech.recarregar) }}>Reabrir</button>}</td></tr>)}</tbody></table></div>
    </>
  )
}

// ---- índices, pós-fixado e reajuste ------------------------------------------------------------------

export function Indices() {
  const [codigo, setCodigo] = useState('CDI')
  const lista = useLista(`/tesouraria/indices?codigo=${codigo}`)
  const [novo, setNovo] = useState({ competencia: hoje().slice(0, 7), percentual: '' })
  const [emp, setEmp] = useState<any | null>(null)
  const [rec, setRec] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  return (
    <>
      <div className="topo"><h1>Índices econômicos</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <select value={codigo} onChange={e => setCodigo(e.target.value)}>{['CDI', 'SELIC', 'IPCA', 'IGPM', 'INPC', 'TR', 'POUPANCA'].map(c => <option key={c}>{c}</option>)}</select>
          <button onClick={async () => { const de = await pedirTexto('Buscar no Bacen desde (AAAA-MM-DD):', `${new Date().getFullYear() - 1}-01-01`); if (de) tentar(async () => { const r: any = await api(`/tesouraria/indices/${codigo}/bcb?de=${de}&ate=${hoje()}`, { method: 'POST' }); setMsg(`${r.importados} competência(s) do Bacen (série ${r.serie}).`) }, setErro, lista.recarregar) }}>Buscar no Bacen</button>
          <label className="botao">Importar CSV<input type="file" hidden onChange={e => { const a = e.target.files?.[0]; if (!a) return; const fd = new FormData(); fd.append('codigo', codigo); fd.append('arquivo', a); tentar(async () => { const r: any = await api('/tesouraria/indices/importar', { form: fd }); setMsg(`${r.importados} importado(s).`) }, setErro, lista.recarregar) }} /></label>
          <button onClick={() => setEmp({ id: '', indice: 'CDI', percentual_indice: 100, competencia: hoje().slice(0, 7), dados: null })}>Empréstimo pós-fixado</button>
          <button onClick={() => setRec({ id: '', indice: 'IPCA', mes_reajuste: new Date().getMonth() + 1, percentual_adicional: 0, dados: null })}>Reajuste de recorrente</button>
        </div></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <div className="filtros">
        <label className="campo">Competência<input type="month" value={novo.competencia} onChange={e => setNovo({ ...novo, competencia: e.target.value })} /></label>
        <label className="campo">% no mês<input type="number" step="0.0001" value={novo.percentual} onChange={e => setNovo({ ...novo, percentual: e.target.value })} /></label>
        <button className="primario" onClick={() => tentar(() => api('/tesouraria/indices', { body: { codigo, competencia: novo.competencia, percentual: Number(novo.percentual) } }), setErro, () => { setNovo({ ...novo, percentual: '' }); lista.recarregar() })}>Registrar</button>
      </div>
      <div className="tabela"><table><thead><tr><th>Competência</th><th className="num">% no mês</th><th>Fonte</th></tr></thead>
        <tbody>{lista.itens.map((i: any) => <tr key={i.id}><td>{i.competencia}</td><td className="num">{Number(i.percentual).toFixed(4)}</td><td>{i.fonte}</td></tr>)}</tbody></table>
        {lista.itens.length === 0 && <div className="vazio">Sem valores para {codigo}.</div>}</div>

      {emp && <Modal titulo="Empréstimo pós-fixado" onFechar={() => setEmp(null)} largo>
        <div className="form">
          <label>Empréstimo (id)<input type="number" value={emp.id} onChange={e => setEmp({ ...emp, id: e.target.value })} /></label>
          <label>Índice<select value={emp.indice} onChange={e => setEmp({ ...emp, indice: e.target.value })}>{['CDI', 'SELIC', 'IPCA', 'IGPM', 'INPC', 'TR'].map(c => <option key={c}>{c}</option>)}</select></label>
          <label>% do índice<input type="number" value={emp.percentual_indice} onChange={e => setEmp({ ...emp, percentual_indice: e.target.value })} /></label>
          <label>Competência a corrigir<input type="month" value={emp.competencia} onChange={e => setEmp({ ...emp, competencia: e.target.value })} /></label>
        </div>
        <div className="botoes">
          <button onClick={() => tentar(async () => { await api(`/tesouraria/emprestimos/${emp.id}/pos-fixado`, { method: 'PUT', body: { indice: emp.indice, percentual_indice: Number(emp.percentual_indice) } }); setEmp({ ...emp, dados: await api(`/tesouraria/emprestimos/${emp.id}/cronograma`) }) }, setErro)}>Configurar</button>
          <button className="primario" onClick={() => tentar(async () => { await api(`/tesouraria/emprestimos/${emp.id}/corrigir?competencia=${emp.competencia}`, { method: 'POST' }); setEmp({ ...emp, dados: await api(`/tesouraria/emprestimos/${emp.id}/cronograma`) }) }, setErro)}>Corrigir competência</button></div>
        {emp.dados && <div className="tabela"><table><thead><tr><th>Parcela</th><th>Vencimento</th><th className="num">Amortização</th><th className="num">Juros</th><th className="num">Valor</th></tr></thead>
          <tbody>{emp.dados.cronograma.map((l: any) => <tr key={l.id}><td>{l.parcela}</td><td>{dataBR(l.vencimento)}</td><td className="num">{brl(l.amortizacao)}</td><td className="num">{brl(l.juros)}</td><td className="num">{brl(l.valor)}</td></tr>)}</tbody></table>
          {emp.dados.correcoes.map((c: any) => <div key={c.id} className="muted">{c.competencia}: {Number(c.percentual_aplicado).toFixed(4)}% · saldo {brl(c.saldo_antes)} → {brl(c.saldo_depois)}</div>)}</div>}
      </Modal>}

      {rec && <Modal titulo="Reajuste de pagamento recorrente" onFechar={() => setRec(null)} largo>
        <div className="form">
          <label>Recorrente (id)<input type="number" value={rec.id} onChange={e => setRec({ ...rec, id: e.target.value })} /></label>
          <label>Índice<select value={rec.indice} onChange={e => setRec({ ...rec, indice: e.target.value })}>{['IPCA', 'IGPM', 'INPC', 'CDI'].map(c => <option key={c}>{c}</option>)}</select></label>
          <label>Mês de reajuste<input type="number" min={1} max={12} value={rec.mes_reajuste} onChange={e => setRec({ ...rec, mes_reajuste: Number(e.target.value) })} /></label>
          <label>Adicional (p.p.)<input type="number" value={rec.percentual_adicional} onChange={e => setRec({ ...rec, percentual_adicional: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
          await api(`/tesouraria/recorrentes/${rec.id}/reajuste`, { method: 'PUT', body: { indice: rec.indice, mes_reajuste: rec.mes_reajuste, percentual_adicional: Number(rec.percentual_adicional) } })
          setRec({ ...rec, dados: await api(`/tesouraria/recorrentes/${rec.id}/agenda`) })
        }, setErro)}>Salvar e ver agenda</button></div>
        {rec.dados && <div className="tabela"><table><thead><tr><th>Competência</th><th>Vencimento</th><th className="num">Valor</th><th>Situação</th></tr></thead>
          <tbody>{rec.dados.agenda.map((a: any) => <tr key={a.competencia}><td>{a.competencia}{a.reajuste && ' · reajuste'}</td><td>{dataBR(a.vencimento)}</td><td className="num">{brl(a.valor)}</td><td>{a.situacao}</td></tr>)}</tbody></table></div>}
      </Modal>}
    </>
  )
}

// ---- régua de cobrança -----------------------------------------------------------------------------

export function Regua() {
  const reguas = useLista('/tesouraria/reguas')
  const fila = useLista('/tesouraria/reguas/fila-manual')
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const etapa = () => ({ dias: 1, acao: 'EMAIL', mensagem: 'Olá {cliente}, o título {documento} de {valor} venceu em {vencimento}.' })
  return (
    <>
      <div className="topo"><h1>Régua de cobrança</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => tentar(async () => { const r: any = await api('/tesouraria/reguas/executar', { method: 'POST' }); setMsg(Object.keys(r).length ? Object.entries(r).map(([k, v]) => `${k}: ${v}`).join(' · ') : 'Nada a fazer hoje.') }, setErro, fila.recarregar)}>Executar agora</button>
          <button className="primario" onClick={() => setForm({ descricao: '', ativa: true, valor_minimo: 0, etapas: [{ dias: -3, acao: 'LEMBRETE', mensagem: 'Olá {cliente}, {documento} vence em {vencimento}.' }, etapa()] })}>Nova régua</button></div></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">Roda todo dia pelo agendador. Cada etapa age uma vez por título (relativa ao vencimento) e registra a ocorrência de cobrança. E-mail sai pelo SMTP
        configurado; bloqueio de crédito entra no cadastro do cliente; negativação, protesto, SMS, WhatsApp, carta e ligação vão para a fila abaixo. Variáveis: {'{cliente} {documento} {valor} {vencimento} {dias}'}.</p>
      <div className="tabela"><table><thead><tr><th>Régua</th><th>Etapas</th><th className="num">Valor mínimo</th><th>Ativa</th><th></th></tr></thead>
        <tbody>{reguas.itens.map((r: any) => <tr key={r.id}><td>{r.descricao}</td><td>{r.etapas.map((e: any) => `${e.dias > 0 ? 'D+' : 'D'}${e.dias} ${e.acao}`).join(' → ')}</td><td className="num">{brl(r.valor_minimo)}</td><td>{r.ativa ? 'sim' : 'não'}</td>
          <td className="acoes"><button className="pequeno" onClick={() => setForm(r)}>Editar</button></td></tr>)}</tbody></table></div>
      <h2>Fila manual</h2>
      <div className="tabela"><table><thead><tr><th>Ação</th><th>Data</th><th>Cliente</th><th>Contato</th><th>Título</th><th className="num">Saldo</th><th>Mensagem</th></tr></thead>
        <tbody>{fila.itens.map((f: any) => <tr key={f.execucao_id}><td>{f.acao}</td><td>{dataBR(f.data)}</td><td>{f.cliente}<div className="muted">{f.documento_cliente}</div></td><td>{f.telefone} {f.email}</td><td>{f.titulo}</td><td className="num">{brl(f.saldo)}</td><td>{f.mensagem}</td></tr>)}</tbody></table>
        {fila.itens.length === 0 && <div className="vazio">Fila vazia.</div>}</div>
      {form && <Modal titulo={form.id ? 'Régua' : 'Nova régua'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Valor mínimo<input type="number" value={form.valor_minimo} onChange={e => setForm({ ...form, valor_minimo: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativa} onChange={e => setForm({ ...form, ativa: e.target.checked })} /> Ativa</label>
        </div>
        <div className="tabela"><table><thead><tr><th>Dia (relativo ao vencimento)</th><th>Ação</th><th>Mensagem</th><th></th></tr></thead>
          <tbody>{form.etapas.map((e: any, i: number) => {
            const set = (k: string, v: any) => setForm({ ...form, etapas: form.etapas.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><input type="number" value={e.dias} onChange={ev => set('dias', Number(ev.target.value))} style={{ width: 70 }} /></td>
              <td><select value={e.acao} onChange={ev => set('acao', ev.target.value)}>{['LEMBRETE', 'EMAIL', 'SMS', 'WHATSAPP', 'LIGACAO', 'CARTA', 'BLOQUEIO_CREDITO', 'NEGATIVACAO', 'PROTESTO'].map(a => <option key={a}>{a}</option>)}</select></td>
              <td><input value={e.mensagem} onChange={ev => set('mensagem', ev.target.value)} style={{ width: '100%' }} /></td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, etapas: form.etapas.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody></table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, etapas: [...form.etapas, etapa()] })}>Adicionar etapa</button>
          <button className="primario" onClick={() => tentar(() => api(form.id ? `/tesouraria/reguas/${form.id}` : '/tesouraria/reguas', { method: form.id ? 'PUT' : 'POST', body: {
            descricao: form.descricao, ativa: form.ativa, valor_minimo: Number(form.valor_minimo), grupo_parceiro_id: form.grupo_parceiro_id ?? null,
            etapas: form.etapas.map((e: any) => ({ dias: Number(e.dias), acao: e.acao, mensagem: e.mensagem })) } }), setErro, () => { setForm(null); reguas.recarregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}
