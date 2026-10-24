import { Fragment, useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, MESES } from '../api'
import DrillConta from '../components/DrillConta'
import Modal from '../components/Modal'

const inicioAno = () => `${hoje().slice(0, 4)}-01-01`
const sinal = (v: number, natureza?: string) => {
  const dc = v >= 0 ? 'D' : 'C'
  return `${brl(Math.abs(v))} ${v === 0 ? '' : dc}`.trim() + (natureza && v !== 0 && ((natureza === 'DEVEDORA') !== (v >= 0)) ? ' *' : '')
}

function useContas() {
  const [contas, setContas] = useState<any[]>([])
  useEffect(() => { api('/contabil/contas?analiticas=true').then(setContas) }, [])
  return contas
}

function Periodo({ valor, onChange }: { valor: { inicio: string; fim: string }; onChange: (v: { inicio: string; fim: string }) => void }) {
  return (
    <>
      <label>De<input type="date" value={valor.inicio} onChange={e => onChange({ ...valor, inicio: e.target.value })} /></label>
      <label>Até<input type="date" value={valor.fim} onChange={e => onChange({ ...valor, fim: e.target.value })} /></label>
    </>
  )
}

export function Lancamentos() {
  const contas = useContas()
  const [centros, setCentros] = useState<any[]>([])
  const [periodo, setPeriodo] = useState({ inicio: inicioAno(), fim: hoje() })
  const [origem, setOrigem] = useState('')
  const [linhas, setLinhas] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [aberto, setAberto] = useState<number | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const qs = new URLSearchParams({ de: periodo.inicio, ate: periodo.fim })
    if (origem) qs.set('origem', origem)
    api(`/contabil/lancamentos?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [periodo, origem])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { api('/contabil/centros-custo').then(setCentros) }, [])
  const [dimensoes, setDimensoes] = useState<any[]>([])
  useEffect(() => { api<any[]>('/contabil/dimensoes').then(d => setDimensoes(d.filter(x => x.ativa))).catch(() => setDimensoes([])) }, [])

  const partidas: any[] = novo?.partidas ?? []
  const deb = partidas.filter(p => p.tipo === 'D').reduce((s, p) => s + Number(p.valor || 0), 0)
  const cred = partidas.filter(p => p.tipo === 'C').reduce((s, p) => s + Number(p.valor || 0), 0)
  const setP = (i: number, k: string, v: string) => setNovo({ ...novo, partidas: partidas.map((p, j) => (j === i ? { ...p, [k]: v } : p)) })

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api('/contabil/lancamentos', { body: { data: novo.data, historico: novo.historico,
        partidas: partidas.map(p => ({ conta_id: Number(p.conta_id), tipo: p.tipo, valor: Number(p.valor),
          centro_custo_id: p.centro_custo_id ? Number(p.centro_custo_id) : null, historico: p.historico || null,
          dimensoes: Object.fromEntries(dimensoes.filter(d => p[`dim_${d.id}`]).map(d => [d.id, Number(p[`dim_${d.id}`])])) })) } })
      setNovo(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const estornar = async (id: number) => {
    if (!confirm('Estornar este lançamento?')) return
    try { await api(`/contabil/lancamentos/${id}/estornar`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo"><h1>Lançamentos contábeis</h1>
        <button className="primario" onClick={() => { setErro(''); setNovo({ data: hoje(), historico: '',
          partidas: [{ tipo: 'D', conta_id: '', valor: '' }, { tipo: 'C', conta_id: '', valor: '' }] }) }}>Lançamento manual</button></div>
      <div className="filtros"><Periodo valor={periodo} onChange={setPeriodo} />
        <label>Origem<select value={origem} onChange={e => setOrigem(e.target.value)}>
          <option value="">Todas</option>{['MANUAL', 'MOVIMENTO', 'BAIXA', 'TITULO', 'FOLHA', 'DEPRECIACAO', 'BAIXA_BEM', 'MOV_BANCARIO', 'APURACAO']
            .map(o => <option key={o}>{o}</option>)}</select></label></div>
      {erro && !novo && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Data</th><th>Histórico</th><th>Origem</th><th className="num">Valor</th><th /></tr></thead>
        <tbody>{linhas.map(l => (
          <Fragment key={l.id}>
            <tr className="clicavel" onClick={() => setAberto(aberto === l.id ? null : l.id)}
              style={l.estornado ? { opacity: 0.6 } : undefined}>
              <td>{l.numero}</td><td>{dataBR(l.data)}</td><td>{l.historico}</td><td>{l.origem}</td><td className="num">{brl(l.valor)}</td>
              <td className="acoes">{!l.estornado && ['MANUAL', 'APURACAO'].includes(l.origem) &&
                <button className="pequeno perigo" onClick={e => { e.stopPropagation(); estornar(l.id) }}>Estornar</button>}</td>
            </tr>
            {aberto === l.id && l.partidas.map((p: any) => (
              <tr key={`p${p.id}`} className="sub"><td /><td>{p.tipo}</td><td colSpan={2}>{p.conta_codigo} - {p.conta_descricao}{p.historico && p.historico !== l.historico ? ` · ${p.historico}` : ''}</td>
                <td className="num">{brl(p.valor)}</td><td /></tr>
            ))}
          </Fragment>
        ))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Nenhum lançamento.</div>}</div>
      {novo && (
        <Modal titulo="Lançamento manual" onFechar={() => setNovo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <div className="form">
              <label className="span1">Data<input type="date" required value={novo.data} onChange={e => setNovo({ ...novo, data: e.target.value })} /></label>
              <label className="span3">Histórico<input required value={novo.historico} onChange={e => setNovo({ ...novo, historico: e.target.value })} /></label>
            </div>
            <div className="tabela" style={{ marginTop: 12 }}><table>
              <thead><tr><th>D/C</th><th>Conta</th><th>Centro de custo</th>{dimensoes.map(d => <th key={d.id}>{d.descricao}</th>)}<th className="num">Valor</th><th /></tr></thead>
              <tbody>{partidas.map((p, i) => (
                <tr key={i}>
                  <td><select value={p.tipo} onChange={e => setP(i, 'tipo', e.target.value)}><option>D</option><option>C</option></select></td>
                  <td><select required value={p.conta_id} onChange={e => setP(i, 'conta_id', e.target.value)} style={{ minWidth: 220 }}>
                    <option value="" />{contas.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select></td>
                  <td><select value={p.centro_custo_id ?? ''} onChange={e => setP(i, 'centro_custo_id', e.target.value)}>
                    <option value="" />{centros.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select></td>
                  {dimensoes.map(d => <td key={d.id}><select value={p[`dim_${d.id}`] ?? ''} onChange={e => setP(i, `dim_${d.id}`, e.target.value)}>
                    <option value="" />{d.valores.filter((v: any) => v.ativo).map((v: any) => <option key={v.id} value={v.id}>{v.codigo} - {v.descricao}</option>)}</select></td>)}
                  <td className="num"><input type="number" step="0.01" min="0.01" required style={{ width: 110 }} value={p.valor} onChange={e => setP(i, 'valor', e.target.value)} /></td>
                  <td>{partidas.length > 2 && <button type="button" className="pequeno perigo" onClick={() => setNovo({ ...novo, partidas: partidas.filter((_, j) => j !== i) })}>×</button>}</td>
                </tr>
              ))}</tbody>
            </table></div>
            <button type="button" style={{ marginTop: 8 }} onClick={() => setNovo({ ...novo, partidas: [...partidas, { tipo: 'D', conta_id: '', valor: '' }] })}>+ Partida</button>
            <div className="totais">
              <div><div className="rotulo">Débitos</div><div className="valor">{brl(deb)}</div></div>
              <div><div className="rotulo">Créditos</div><div className="valor">{brl(cred)}</div></div>
              <div><div className="rotulo">Diferença</div><div className={`valor${Math.abs(deb - cred) > 0.001 ? ' debito' : ''}`}>{brl(deb - cred)}</div></div>
            </div>
            <div className="botoes"><button type="button" onClick={() => setNovo(null)}>Cancelar</button>
              <button className="primario" disabled={Math.abs(deb - cred) > 0.001 || deb === 0}>Lançar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

export function Balancete() {
  const [periodo, setPeriodo] = useState({ inicio: inicioAno(), fim: hoje() })
  const [linhas, setLinhas] = useState<any[]>([])
  const [drill, setDrill] = useState<number | null>(null)
  useEffect(() => { api(`/contabil/balancete?inicio=${periodo.inicio}&fim=${periodo.fim}`).then(setLinhas) }, [periodo])
  return (
    <>
      <div className="topo"><h1>Balancete de verificação</h1></div>
      <div className="filtros"><Periodo valor={periodo} onChange={setPeriodo} /></div>
      <div className="tabela"><table>
        <thead><tr><th>Conta</th><th>Descrição</th><th className="num">Saldo anterior</th><th className="num">Débitos</th>
          <th className="num">Créditos</th><th className="num">Saldo atual</th></tr></thead>
        <tbody>{linhas.map(l => (
          <tr key={l.conta_id} className="clicavel" title="Abrir os lançamentos e os documentos" onClick={() => setDrill(l.conta_id)}
            style={{ fontWeight: l.tipo === 'SINTETICA' ? 600 : 400 }}>
            <td style={{ paddingLeft: 10 + (l.nivel - 1) * 14 }}>{l.codigo}</td><td>{l.descricao}</td>
            <td className="num">{sinal(l.saldo_anterior)}</td><td className="num">{brl(l.debitos)}</td>
            <td className="num">{brl(l.creditos)}</td><td className="num">{sinal(l.saldo_atual, l.tipo === 'ANALITICA' ? l.natureza : undefined)}</td>
          </tr>
        ))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Sem movimento.</div>}</div>
      <p className="muted">* saldo contrário à natureza da conta. Clique na conta para ver os lançamentos e abrir o documento de origem.</p>
      {drill && <DrillConta contaId={drill} inicio={periodo.inicio} fim={periodo.fim} onFechar={() => setDrill(null)} />}
    </>
  )
}

export function Razao() {
  const contas = useContas()
  const [periodo, setPeriodo] = useState({ inicio: inicioAno(), fim: hoje() })
  const [conta, setConta] = useState('')
  const [razao, setRazao] = useState<any | null>(null)
  useEffect(() => {
    if (conta) api(`/contabil/razao?conta_id=${conta}&inicio=${periodo.inicio}&fim=${periodo.fim}`).then(setRazao)
  }, [conta, periodo])
  return (
    <>
      <div className="topo"><h1>Razão contábil</h1></div>
      <div className="filtros">
        <label>Conta<select value={conta} onChange={e => setConta(e.target.value)} style={{ minWidth: 260 }}>
          <option value="" />{contas.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select></label>
        <Periodo valor={periodo} onChange={setPeriodo} />
      </div>
      {razao && (
        <div className="tabela"><table>
          <thead><tr><th>Data</th><th>Lanç.</th><th>Histórico</th><th className="num">Débito</th><th className="num">Crédito</th><th className="num">Saldo</th></tr></thead>
          <tbody>
            <tr className="sub"><td colSpan={5}>Saldo anterior</td><td className="num">{sinal(razao.saldo_anterior)}</td></tr>
            {razao.linhas.map((l: any, i: number) => (
              <tr key={i}><td>{dataBR(l.data)}</td><td>{l.numero}</td><td>{l.historico}</td>
                <td className="num">{l.debito ? brl(l.debito) : ''}</td><td className="num">{l.credito ? brl(l.credito) : ''}</td>
                <td className="num">{sinal(l.saldo)}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
    </>
  )
}

export function Dre() {
  const [periodo, setPeriodo] = useState({ inicio: inicioAno(), fim: hoje() })
  const [dre, setDre] = useState<any | null>(null)
  useEffect(() => { api(`/contabil/dre?inicio=${periodo.inicio}&fim=${periodo.fim}`).then(setDre) }, [periodo])
  return (
    <>
      <div className="topo"><h1>Demonstração do resultado (DRE)</h1></div>
      <div className="filtros"><Periodo valor={periodo} onChange={setPeriodo} /></div>
      {dre && (
        <div className="tabela" style={{ maxWidth: 720 }}><table><tbody>
          {dre.linhas.map((l: any) => (
            <Fragment key={l.descricao}>
              <tr style={{ fontWeight: l.total ? 700 : 500, background: l.total ? 'var(--surface-2)' : undefined }}>
                <td>{l.descricao}</td><td className={`num${l.valor < 0 ? ' debito' : ''}`}>{brl(l.valor)}</td></tr>
              {l.contas.map((c: any) => (
                <tr key={c.codigo} className="sub"><td style={{ paddingLeft: 28 }}>{c.codigo} - {c.descricao}</td><td className="num">{brl(c.valor)}</td></tr>
              ))}
            </Fragment>
          ))}
        </tbody></table></div>
      )}
    </>
  )
}

export function Balanco() {
  const [data, setData] = useState(hoje())
  const [b, setB] = useState<any | null>(null)
  useEffect(() => { api(`/contabil/balanco?data=${data}`).then(setB) }, [data])
  return (
    <>
      <div className="topo"><h1>Balanço patrimonial</h1></div>
      <div className="filtros"><label>Data-base<input type="date" value={data} onChange={e => setData(e.target.value)} /></label></div>
      {b && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Ativo</div><div className="valor">{brl(b.ativo)}</div></div>
          <div className="card kpi"><div className="rotulo">Passivo</div><div className="valor">{brl(b.passivo)}</div></div>
          <div className="card kpi"><div className="rotulo">Patrimônio líquido</div><div className="valor">{brl(b.patrimonio_liquido)}</div></div>
          <div className="card kpi"><div className="rotulo">Resultado não apurado</div><div className="valor">{brl(b.resultado_nao_apurado)}</div></div>
          <div className={`card kpi${b.fechado ? '' : ' alerta'}`}><div className="rotulo">Passivo + PL + resultado</div>
            <div className="valor">{brl(b.total_passivo_pl)}</div><div className="rotulo">{b.fechado ? 'Balanço fechado' : 'Diferença com o ativo!'}</div></div>
        </div>
      )}
    </>
  )
}

export function Orcamento() {
  const contas = useContas()
  const [ano, setAno] = useState(Number(hoje().slice(0, 4)))
  const [linhas, setLinhas] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api(`/contabil/orcado-realizado?ano=${ano}`).then(setLinhas) }, [ano])
  useEffect(() => { carregar() }, [carregar])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api('/contabil/orcamentos', { method: 'PUT', body: { conta_id: Number(novo.conta_id), ano, mes: Number(novo.mes), valor: Number(novo.valor) } })
      setNovo(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Orçado x realizado</h1>
        <button className="primario" onClick={() => setNovo({ conta_id: '', mes: 1, valor: '' })}>Lançar orçamento</button></div>
      <div className="filtros"><label>Ano<input type="number" style={{ width: 90 }} value={ano} onChange={e => setAno(Number(e.target.value))} /></label></div>
      <div className="tabela"><table>
        <thead><tr><th>Conta</th><th>Mês</th><th className="num">Orçado</th><th className="num">Realizado</th><th className="num">Variação</th><th className="num">%</th></tr></thead>
        <tbody>{linhas.map((l, i) => (
          <tr key={i}><td>{l.conta}</td><td>{MESES[l.mes - 1]}</td><td className="num">{brl(l.orcado)}</td><td className="num">{brl(l.realizado)}</td>
            <td className={`num${l.variacao > 0 ? ' debito' : ''}`}>{brl(l.variacao)}</td><td className="num">{l.percentual ?? ''}</td></tr>
        ))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Sem orçamento para o ano.</div>}</div>
      {novo && (
        <Modal estreito titulo="Orçamento" onFechar={() => setNovo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar} className="form">
            <label className="span4">Conta<select required value={novo.conta_id} onChange={e => setNovo({ ...novo, conta_id: e.target.value })}>
              <option value="" />{contas.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select></label>
            <label className="span2">Mês<select value={novo.mes} onChange={e => setNovo({ ...novo, mes: e.target.value })}>
              {MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
            <label className="span2">Valor<input type="number" step="0.01" required value={novo.valor} onChange={e => setNovo({ ...novo, valor: e.target.value })} /></label>
            <div className="span4 botoes"><button type="button" onClick={() => setNovo(null)}>Cancelar</button><button className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

export function Periodos() {
  const [ano, setAno] = useState(Number(hoje().slice(0, 4)))
  const [periodos, setPeriodos] = useState<any[]>([])
  const [dataApuracao, setDataApuracao] = useState(`${hoje().slice(0, 4)}-12-31`)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = () => api('/contabil/periodos').then(setPeriodos)
  useEffect(() => { carregar() }, [])
  const fechado = (mes: number) => periodos.some(p => p.ano === ano && p.mes === mes && p.fechado)
  const alternar = async (mes: number) => {
    setErro(''); setMsg('')
    try { await api('/contabil/periodos', { method: 'PUT', body: { ano, mes, fechado: !fechado(mes) } }); carregar() }
    catch (e: any) { setErro(e.message) }
  }
  const apurar = async () => {
    if (!confirm('Encerrar as contas de resultado contra Lucros/Prejuízos acumulados?')) return
    setErro(''); setMsg('')
    try { const l = await api('/contabil/apuracao-resultado', { body: { data: dataApuracao } }); setMsg(`Lançamento ${l.numero} gerado.`) }
    catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Períodos contábeis e apuração do resultado</h1></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="ok">{msg}</div>}
      <div className="filtros"><label>Ano<input type="number" style={{ width: 90 }} value={ano} onChange={e => setAno(Number(e.target.value))} /></label></div>
      <div className="cards">
        {MESES.map((m, i) => (
          <button key={m} className={`card kpi${fechado(i + 1) ? ' fechado' : ''}`} onClick={() => alternar(i + 1)}>
            <div className="rotulo">{m}/{ano}</div><div className="valor">{fechado(i + 1) ? 'Fechado' : 'Aberto'}</div>
          </button>
        ))}
      </div>
      <div className="card" style={{ maxWidth: 520 }}>
        <h2>Apuração do resultado do exercício</h2>
        <p className="muted">Zera receitas, custos e despesas do ano contra a conta do parâmetro RESULTADO_EXERCICIO.</p>
        <div className="filtros"><label>Data<input type="date" value={dataApuracao} onChange={e => setDataApuracao(e.target.value)} /></label>
          <button className="primario" onClick={apurar}>Apurar resultado</button></div>
      </div>
    </>
  )
}

export function Parametros() {
  const contas = useContas()
  const [params, setParams] = useState<Record<string, string>>({})
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const CHAVES: [string, string][] = [
    ['CLIENTES', 'Clientes (contas a receber)'], ['FORNECEDORES', 'Fornecedores (contas a pagar)'],
    ['JUROS_RECEBIDOS', 'Juros/multas recebidos'], ['JUROS_PAGOS', 'Juros/multas pagos'],
    ['DESCONTOS_CONCEDIDOS', 'Descontos concedidos'], ['DESCONTOS_OBTIDOS', 'Descontos obtidos'],
    ['RESULTADO_EXERCICIO', 'Lucros/prejuízos acumulados (apuração)'], ['CUSTO_BAIXA_ATIVO', 'Custo de baixa de imobilizado'],
    ['DESPESA_SALARIOS', 'Despesa com salários'], ['SALARIOS_A_PAGAR', 'Salários a pagar'], ['INSS_A_RECOLHER', 'INSS a recolher'],
    ['IRRF_A_RECOLHER', 'IRRF a recolher'], ['OUTROS_DESCONTOS_FOLHA', 'Outros descontos da folha'], ['DESPESA_FGTS', 'Despesa de FGTS'],
    ['FGTS_A_RECOLHER', 'FGTS a recolher'], ['DESPESA_INSS_PATRONAL', 'Despesa de INSS patronal'],
  ]
  useEffect(() => {
    api('/contabil/parametros').then((l: any[]) => setParams(Object.fromEntries(l.map(p => [p.chave, String(p.conta_id)]))))
  }, [])
  const salvar = async (chave: string, conta: string) => {
    setErro(''); setMsg('')
    setParams(p => ({ ...p, [chave]: conta }))
    if (!conta) return
    try { await api('/contabil/parametros', { method: 'PUT', body: { chave, conta_id: Number(conta) } }); setMsg('Parâmetro salvo.') }
    catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Parâmetros de integração contábil</h1></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="ok">{msg}</div>}
      <div className="card form" style={{ maxWidth: 900 }}>
        {CHAVES.map(([chave, nome]) => (
          <label key={chave} className="span2">{nome}
            <select value={params[chave] ?? ''} onChange={e => salvar(chave, e.target.value)}>
              <option value="" />{contas.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select>
          </label>
        ))}
      </div>
    </>
  )
}
