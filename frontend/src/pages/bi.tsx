// BI analytics e inteligência (Atlas ERP-0384 a ERP-0396) — claude-1
// Gráficos em SVG/CSS próprios (sem biblioteca): uma série em azul, duas séries com legenda, rótulos no texto.
import { useCallback, useEffect, useId, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, baixar, brl, dataBR, hoje, inicioMes, num } from '../api'
import Modal from '../components/Modal'
import TituloFicha from '../components/TituloFicha'
import { confirmar as confirmarDialogo, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const B = '/bi'
async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const confirmar = async (texto: string) => await confirmarDialogo(texto)
const pedir = async (texto: string) => (await pedirTexto(texto)) || ''

export function fmt(v: number | null | undefined, unidade?: string) {
  if (v === null || v === undefined) return '—'
  if (unidade === 'MOEDA') return brl(v)
  if (unidade === 'PERCENTUAL') return `${num(v)}%`
  if (unidade === 'DIAS') return `${num(v, 0)} dias`
  return num(v, Number.isInteger(v) ? 0 : 2)
}
const compacto = (v: number) => Math.abs(v) >= 1e6 ? `${num(v / 1e6, 1)} mi` : Math.abs(v) >= 1e3 ? `${num(v / 1e3, 1)} mil` : num(v, 0)
const SIT: Record<string, [string, string]> = {
  OK: ['FATURADO', '✓ OK'], ATENCAO: ['APROVADO', '! Atenção'], CRITICO: ['CANCELADO', '✕ Crítico'],
  SEM_META: ['', 'Sem meta'], SEM_VALOR: ['', 'Sem valor'], SEM_PERMISSAO: ['', 'Sem permissão'],
}
const Situacao = ({ s }: { s: string }) => <span className={`status ${SIT[s]?.[0] ?? (['ENCERRADO', 'SUCESSO', 'TRATADA', 'SEM_ACHADO', 'RECONHECIDO', 'RESOLVIDO'].includes(s) ? 'FATURADO' : ['ERRO', 'DISPARADO', 'CRITICA', 'ALTA'].includes(s) ? 'CANCELADO' : 'ABERTO')}`}>{SIT[s]?.[1] ?? rotuloCodigo(s)}</span>
function Kpi({ rotulo, valor, sub, alerta, onClick }: { rotulo: string; valor: React.ReactNode; sub?: React.ReactNode; alerta?: boolean; onClick?: () => void }) {
  return <div className={`card kpi${alerta ? ' alerta' : ''}${onClick ? ' clicavel' : ''}`} onClick={onClick} title={onClick ? 'Ver os documentos de origem' : undefined}>
    <div className="rotulo">{rotulo}</div><div className="valor">{valor}</div>{sub && <div className="variacao">{sub}</div>}</div>
}
const PERIODOS = [['MES_ATUAL', 'Mês atual'], ['MES_ANTERIOR', 'Mês anterior'], ['HOJE', 'Hoje'], ['ULTIMOS_7', 'Últimos 7 dias'], ['ULTIMOS_30', 'Últimos 30 dias'],
  ['ULTIMOS_90', 'Últimos 90 dias'], ['TRIMESTRE', 'Trimestre'], ['ANO_ATUAL', 'Ano atual'], ['ULTIMOS_12', 'Últimos 12 meses']]
const SelPeriodo = ({ value, onChange, personalizado }: { value: string; onChange: (v: string) => void; personalizado?: boolean }) =>
  <select value={value} onChange={e => onChange(e.target.value)}>{PERIODOS.map(([k, r]) => <option key={k} value={k}>{r}</option>)}
    {personalizado && <option value="PERSONALIZADO">Personalizado</option>}</select>

function useUsuarios() {
  const [u, setU] = useState<any[]>([])
  useEffect(() => { api<any[]>(`${B}/usuarios`).then(setU).catch(() => undefined) }, [])
  return u
}
function Destinatarios({ usuarios, value, onChange }: { usuarios: any[]; value: number[]; onChange: (v: number[]) => void }) {
  return <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>{usuarios.map(u => <label key={u.id} className="check">
    <input type="checkbox" checked={value.includes(u.id)} onChange={e => onChange(e.target.checked ? [...value, u.id] : value.filter(x => x !== u.id))} />{u.nome}</label>)}</div>
}

// ---- gráficos -------------------------------------------------------------------------------------------------

type Serie = { nome: string; cor: string; valores: (number | null)[]; tracejada?: boolean }
const COR1 = 'var(--bi-serie-1, #8A7418)'  // claude-2: paleta da marca validada (dataviz)
const COR2 = 'var(--bi-serie-2, #1A73A6)'

function escala(valores: number[]) {
  const max = Math.max(0, ...valores), min = Math.min(0, ...valores)
  const passo = (max - min) / 3 || 1
  return { max: max === min ? max + 1 : max, min, marcas: [0, 1, 2, 3].map(i => min + passo * i) }
}

/** Colunas (uma série) com linha de meta opcional; dica com o valor exato ao passar o mouse. */
export function Colunas({ rotulos, valores, unidade, meta, altura = 260 }: { rotulos: string[]; valores: (number | null)[]; unidade?: string; meta?: number | null; altura?: number }) {
  const W = 960, H = altura, esq = 64, base = H - 26, topo = 12
  const vs = valores.map(v => v ?? 0)
  const { max, min, marcas } = escala([...vs, meta ?? 0])
  const y = (v: number) => base - ((v - min) / (max - min)) * (base - topo)
  const larg = (W - esq - 8) / Math.max(1, vs.length)
  const barra = Math.min(36, larg * 0.6)
  const gid = useId().replace(/:/g, '')  // Liquid Glass: degradê vertical da cor da série, estilo Apple
  if (!vs.some(v => v !== 0)) return <div className="vazio grafico-vazio">Sem movimento no período.</div>  // claude-2
  return <svg className="bi-grafico" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Gráfico de colunas">
    <defs><linearGradient id={`col${gid}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={COR1} /><stop offset="1" stopColor={COR1} stopOpacity={0.62} /></linearGradient></defs>
    {marcas.map((m, i) => <g key={i}><line x1={esq} x2={W - 4} y1={y(m)} y2={y(m)} stroke="var(--bi-grade, #e6e3da)" strokeDasharray={m === 0 ? undefined : '3 4'} /><text x={esq - 6} y={y(m) + 4} textAnchor="end">{compacto(m)}</text></g>)}
    {vs.map((v, i) => {
      const x = esq + i * larg + (larg - barra) / 2, y0 = y(0), y1 = y(v), h = Math.abs(y0 - y1), r = Math.min(barra * 0.32, 8, h)
      const d = v >= 0 ? `M${x},${y0} V${y1 + r} Q${x},${y1} ${x + r},${y1} H${x + barra - r} Q${x + barra},${y1} ${x + barra},${y1 + r} V${y0} Z`
        : `M${x},${y0} V${y1 - r} Q${x},${y1} ${x + r},${y1} H${x + barra - r} Q${x + barra},${y1} ${x + barra},${y1 - r} V${y0} Z`
      return <g key={i}>
        <path className="alvo" d={d} fill={v < 0 ? 'var(--danger)' : `url(#col${gid})`}><title>{`${rotulos[i]}: ${fmt(valores[i], unidade)}`}</title></path>
        {(vs.length <= 12 || i % Math.ceil(vs.length / 12) === 0) && <text x={x + barra / 2} y={H - 8} textAnchor="middle">{rotulos[i]}</text>}
      </g>
    })}
    {meta !== undefined && meta !== null && <g><line x1={esq} x2={W - 4} y1={y(meta)} y2={y(meta)} stroke="var(--bi-serie-2, var(--text))" strokeWidth={1.5} strokeDasharray="6 5" /><text x={W - 6} y={y(meta) - 4} textAnchor="end">Meta {compacto(meta)}</text></g>}
  </svg>
}

/** Linhas com marcadores, faixa de intervalo opcional e legenda a partir de duas séries. */
export function Linhas({ rotulos, series, faixa, unidade }: { rotulos: string[]; series: Serie[]; faixa?: ({ inf: number; sup: number } | null)[]; unidade?: string }) {
  const W = 960, H = 280, esq = 64, base = H - 26, topo = 12
  const todos = [...series.flatMap(s => s.valores.filter((v): v is number => v !== null)), ...(faixa ?? []).flatMap(f => f ? [f.inf, f.sup] : [])]
  const { max, min, marcas } = escala(todos)
  const y = (v: number) => base - ((v - min) / (max - min)) * (base - topo)
  const passo = (W - esq - 16) / Math.max(1, rotulos.length - 1)
  const x = (i: number) => esq + 8 + i * passo
  const [foco, setFoco] = useState<number | null>(null)
  const gid = useId().replace(/:/g, '')
  const curva = (p: [number, number][]) => p.length < 2 ? '' : p.reduce((d, [px, py], i) => {  // Catmull-Rom → Bézier (curva suave da Apple)
    if (i === 0) return `M${px},${py}`
    const [x0, y0] = p[Math.max(0, i - 2)], [x1, y1] = p[i - 1], [x3, y3] = p[Math.min(p.length - 1, i + 1)]
    return `${d} C${x1 + (px - x0) / 6},${y1 + (py - y0) / 6} ${px - (x3 - x1) / 6},${py - (y3 - y1) / 6} ${px},${py}`
  }, '')
  const faixaPts = (faixa ?? []).map((f, i) => f ? { i, ...f } : null).filter(Boolean) as { i: number; inf: number; sup: number }[]
  if (!todos.some(v => v !== 0)) return <div className="vazio grafico-vazio">Sem movimento no período.</div>  // claude-2
  return <>
    {series.length > 1 && <div className="bi-legenda">{series.map(s => <span key={s.nome}><i style={{ background: s.cor }} />{s.nome}</span>)}
      {faixaPts.length > 0 && <span><i style={{ background: 'var(--bi-faixa)', height: 10 }} />Intervalo de confiança</span>}</div>}
    <svg className="bi-grafico" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Gráfico de linhas" onMouseLeave={() => setFoco(null)}>
      {marcas.map((m, i) => <g key={i}><line x1={esq} x2={W - 4} y1={y(m)} y2={y(m)} stroke="var(--bi-grade, #e6e3da)" strokeDasharray={m === 0 ? undefined : '3 4'} /><text x={esq - 6} y={y(m) + 4} textAnchor="end">{compacto(m)}</text></g>)}
      {faixaPts.length > 1 && <path d={`M${faixaPts.map(p => `${x(p.i)},${y(p.sup)}`).join(' L')} L${[...faixaPts].reverse().map(p => `${x(p.i)},${y(p.inf)}`).join(' L')} Z`} fill="var(--bi-faixa)" />}
      {series.map((s, k) => {
        const pts = s.valores.map((v, i) => v === null ? null : [x(i), y(v)] as [number, number]).filter((p): p is [number, number] => p !== null)
        const d = curva(pts)
        const area = k === 0 && !s.tracejada && pts.length > 1
        return <g key={s.nome}>
          {area && <><defs><linearGradient id={`area${gid}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={s.cor} stopOpacity={0.24} /><stop offset="1" stopColor={s.cor} stopOpacity={0} /></linearGradient></defs>
            <path d={`${d} L${pts[pts.length - 1][0]},${base} L${pts[0][0]},${base} Z`} fill={`url(#area${gid})`} /></>}
          <path d={d} fill="none" stroke={s.cor} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={s.tracejada ? '5 4' : undefined} />
          {s.valores.map((v, i) => v === null ? null : <circle key={i} cx={x(i)} cy={y(v)} r={foco === i ? 5.5 : 3} fill={foco === i ? 'var(--surface)' : s.cor} stroke={s.cor} strokeWidth={foco === i ? 3 : 0} />)}
        </g>
      })}
      {rotulos.map((r, i) => <g key={i}>
        {(rotulos.length <= 12 || i % Math.ceil(rotulos.length / 12) === 0) && <text x={x(i)} y={H - 8} textAnchor="middle">{r}</text>}
        <rect x={x(i) - passo / 2} y={topo} width={passo} height={base - topo} fill="transparent" onMouseEnter={() => setFoco(i)}>
          <title>{[r, ...series.filter(s => s.valores[i] !== null).map(s => `${s.nome}: ${fmt(s.valores[i], unidade)}`),
            ...(faixa?.[i] ? [`Intervalo: ${fmt(faixa[i]!.inf, unidade)} a ${fmt(faixa[i]!.sup, unidade)}`] : [])].join('\n')}</title>
        </rect>
      </g>)}
      {foco !== null && <line x1={x(foco)} x2={x(foco)} y1={topo} y2={base} stroke="var(--muted)" strokeOpacity={0.5} pointerEvents="none" />}
    </svg>
  </>
}

/** Barras horizontais (ranking): rótulo, trilho e valor em texto. */
export function BarrasH({ itens, unidade, max = 12 }: { itens: { rotulo: string; valor: number | null }[]; unidade?: string; max?: number }) {
  const lista = itens.slice(0, max)
  const maior = Math.max(1, ...lista.map(i => Math.abs(i.valor ?? 0)))
  if (!lista.length) return <div className="vazio">Sem dados no período.</div>
  return <div className="bi-barras">{lista.map((i, k) => <div className="linha" key={k} title={`${i.rotulo}: ${fmt(i.valor, unidade)}`}>
    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{i.rotulo}</span>
    <div className="trilho"><div className={`barra${(i.valor ?? 0) < 0 ? ' negativa' : ''}`} style={{ width: `${Math.abs(i.valor ?? 0) / maior * 100}%` }} /></div>
    <span className="num">{fmt(i.valor, unidade)}</span></div>)}</div>
}

/** Medidor semicircular do realizado contra a meta. */
export function Medidor({ valor, meta, unidade, situacao }: { valor: number | null; meta: number | null; unidade?: string; situacao?: string }) {
  const teto = Math.max(Math.abs(meta ?? 0) * 1.5, Math.abs(valor ?? 0), 1)
  const frac = Math.max(0, Math.min(1, (valor ?? 0) / teto))
  const ponto = (f: number, r: number) => [100 - r * Math.cos(Math.PI * f), 100 - r * Math.sin(Math.PI * f)]
  const [ax, ay] = ponto(frac, 80)
  const [mx1, my1] = ponto(Math.min(1, (meta ?? 0) / teto), 70), [mx2, my2] = ponto(Math.min(1, (meta ?? 0) / teto), 92)
  const cor = situacao === 'CRITICO' ? 'var(--danger)' : situacao === 'ATENCAO' ? 'var(--warning)' : COR1
  return <svg className="bi-grafico" viewBox="0 0 200 120" role="img" aria-label={`Medidor: ${fmt(valor, unidade)} de meta ${fmt(meta, unidade)}`} style={{ maxWidth: 240, margin: '0 auto' }}>
    <path d="M20,100 A80,80 0 0 1 180,100" fill="none" stroke="var(--bi-trilho, var(--surface-2))" strokeWidth={16} strokeLinecap="round" />
    {frac > 0 && <path d={`M20,100 A80,80 0 0 1 ${ax},${ay}`} fill="none" stroke={cor} strokeWidth={16} strokeLinecap="round" />}
    {meta !== null && <line x1={mx1} y1={my1} x2={mx2} y2={my2} stroke="var(--text)" strokeWidth={2} />}
    <text x={100} y={92} textAnchor="middle" style={{ fill: 'var(--text)', fontSize: 17, fontWeight: 650, letterSpacing: '-.02em' }}>{fmt(valor, unidade)}</text>
    <text x={100} y={112} textAnchor="middle">meta {fmt(meta, unidade)}</text>
  </svg>
}

// ---- rastreio até o documento --------------------------------------------------------------------------------

function TabelaDocumentos({ docs, unidade }: { docs: any[]; unidade?: string }) {
  const [ficha, setFicha] = useState<number | null>(null)
  return <>
    <div className="tabela"><table>
      <thead><tr><th>Documento</th><th>Data</th><th>Parceiro</th><th>Detalhe</th><th className="num">Valor</th><th></th></tr></thead>
      <tbody>{docs.map((d, i) => <tr key={i}>
        <td>{d.documento}</td><td>{dataBR(d.data)}</td><td>{d.parceiro ?? '—'}</td><td className="muted">{d.detalhe}</td>
        <td className="num">{fmt(d.valor, ['PERCENTUAL', 'DIAS', 'NUMERO'].includes(unidade ?? '') ? 'NUMERO' : 'MOEDA')}</td>
        <td>{d.tipo === 'TITULO' ? <button className="pequeno" onClick={() => setFicha(d.id)}>Abrir título</button> : <Link to={d.link}>Abrir</Link>}</td></tr>)}</tbody>
    </table>{docs.length === 0 && <div className="vazio">Nenhum documento no período.</div>}</div>
    {ficha && <TituloFicha id={ficha} onFechar={() => setFicha(null)} />}
  </>
}

export function Rastreio({ codigo, inicio, fim, onFechar }: { codigo: string; inicio: string; fim: string; onFechar: () => void }) {
  const [r, setR] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${B}/metricas/${codigo}/documentos?inicio=${inicio}&fim=${fim}`).then(setR).catch(e => setErro(e.message)) }, [codigo, inicio, fim])
  return <Modal titulo={r ? `${r.nome} — rastreio até o documento` : 'Rastreio'} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    {r && <>
      <div className="cards"><Kpi rotulo="Valor do indicador" valor={fmt(r.valor, r.unidade)} sub={r.posicao ? 'posição atual' : `${dataBR(r.inicio)} a ${dataBR(r.fim)}`} />
        <Kpi rotulo="Documentos" valor={r.quantidade} sub={r.truncado ? 'lista limitada a 500' : undefined} />
        {r.confere !== null && <Kpi rotulo="Soma dos documentos" valor={fmt(r.soma_documentos, r.unidade === 'MOEDA' ? 'MOEDA' : 'NUMERO')} sub={r.confere ? '✓ confere com o valor' : '✕ não confere'} alerta={!r.confere} />}</div>
      <p className="muted">Fórmula: {r.formula}. Fonte: {r.fonte}.</p>
      <TabelaDocumentos docs={r.documentos} unidade={r.unidade} />
    </>}
  </Modal>
}

// ---- painel executivo (ERP-0384) -----------------------------------------------------------------------------

const MODULOS: Record<string, string> = { VENDAS: 'Vendas', COMERCIAL: 'Comercial', FINANCEIRO: 'Financeiro', FISCAL: 'Fiscal', CONTABIL: 'Contábil',
  ESTOQUE: 'Estoque', COMPRAS: 'Compras', RH: 'RH', SERVICOS: 'Serviços', CONTRATOS: 'Contratos' }

/** Telas abaixo de 480 px: o painel mostra só os indicadores (sem gráficos). */
function useCompacto() {
  const consulta = '(max-width: 479px)'
  const [c, setC] = useState(() => typeof window !== 'undefined' && window.matchMedia(consulta).matches)
  useEffect(() => {
    const m = window.matchMedia(consulta)
    const f = () => setC(m.matches)
    m.addEventListener('change', f)
    return () => m.removeEventListener('change', f)
  }, [])
  return c
}

export function PainelExecutivo() {
  const [f, setF] = useState({ inicio: inicioMes(), fim: hoje(), modulo: '' })
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [rastro, setRastro] = useState<string | null>(null)
  const carregar = useCallback(() => {
    const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v))
    api(`${B}/executivo?${p}`).then(setD).catch(e => setErro(e.message))
  }, [f])
  useEffect(carregar, [carregar])
  const variacao = (m: any) => m.posicao ? 'posição atual' : m.variacao_percentual === null ? 'sem base anterior' : `${m.variacao_percentual >= 0 ? '▲' : '▼'} ${num(Math.abs(m.variacao_percentual))}% vs. período anterior`
  const compacto = useCompacto() // claude-2 — V10 pacote E (V10-BI-02): abaixo de 480 px só o essencial
  return <>
    <div className="topo"><h1>Painel executivo</h1>{d && <span className="muted">Atualizado em {dataBR(d.atualizado_em)} {String(d.atualizado_em).slice(11, 16)} · {d.coligada}</span>}</div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>De<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
      <label>Até<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label>
      <label>Módulo<select value={f.modulo} onChange={e => setF({ ...f, modulo: e.target.value })}><option value="">Todos</option>
        {Object.entries(MODULOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <button onClick={carregar}>Atualizar</button>
    </div>
    {d && <>
      {d.indicadores.length > 0 && <div className="card" style={{ marginBottom: 12 }}>
        <h2>Indicadores com meta</h2>
        <div className="tabela"><table><thead><tr><th>Código</th><th>Indicador</th><th className="num">Valor</th><th className="num">Meta</th><th className="num">Desvio</th><th className="num">Desvio %</th><th>Situação</th></tr></thead>
          <tbody>{d.indicadores.map((i: any) => <tr key={i.id}><td>{i.codigo}</td><td>{i.nome}</td><td className="num">{fmt(i.valor, i.unidade)}</td>
            <td className="num">{fmt(i.meta, i.unidade)}</td><td className="num">{fmt(i.desvio, i.unidade)}</td><td className="num">{i.desvio_percentual === null ? '—' : `${num(i.desvio_percentual)}%`}</td>
            <td><Situacao s={i.situacao} /></td></tr>)}</tbody></table></div>
        <p className="muted"><Link to="/bi/indicadores">Gerenciar indicadores e metas</Link></p>
      </div>}
      {d.serie_faturamento && !compacto && <div className="card" style={{ marginBottom: 12 }}>
        <h2>Faturamento — últimos 12 meses</h2>
        <Colunas rotulos={d.serie_faturamento.map((p: any) => p.competencia.slice(5) + '/' + p.competencia.slice(2, 4))} valores={d.serie_faturamento.map((p: any) => p.valor)} unidade="MOEDA" />
      </div>}
      {compacto && d.serie_faturamento && <p className="muted">Modo compacto: o gráfico de faturamento aparece em telas maiores.</p>}
      {d.modulos.map((g: any) => <div className="bi-modulo" key={g.modulo}><h2>{MODULOS[g.modulo] ?? g.modulo}</h2>
        <div className="cards">{g.metricas.map((m: any) => <Kpi key={m.codigo} rotulo={m.nome} valor={fmt(m.valor, m.unidade)} sub={variacao(m)}
          onClick={m.rastreavel ? () => setRastro(m.codigo) : undefined} />)}</div></div>)}
      {d.modulos.length === 0 && <div className="vazio">Seu perfil não tem acesso aos módulos de origem dos indicadores.</div>}
    </>}
    {rastro && <Rastreio codigo={rastro} inicio={f.inicio} fim={f.fim} onFechar={() => setRastro(null)} />}
  </>
}

// ---- indicadores com metas e desvios -------------------------------------------------------------------------

export function Indicadores() {
  const [f, setF] = useState({ inicio: inicioMes(), fim: hoje() })
  const [lista, setLista] = useState<any[]>([])
  const [metricas, setMetricas] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [teste, setTeste] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [hist, setHist] = useState<any[] | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`${B}/indicadores/desvios?inicio=${f.inicio}&fim=${f.fim}`).then((r: any) => setLista(r.indicadores)).catch(e => setErro(e.message))
  }, [f])
  useEffect(carregar, [carregar])
  useEffect(() => { api<any[]>(`${B}/metricas`).then(setMetricas).catch(() => undefined) }, [])
  const novo = { codigo: '', nome: '', modulo: 'GERAL', formula: '', unidade: 'PERCENTUAL', meta: '', sentido: 'MAIOR', tolerancia_percentual: 10, exibir_painel: true, ativo: true }
  const corpo = () => ({ ...form, meta: form.meta === '' || form.meta === null ? null : Number(form.meta) })
  const salvar = () => tentar(() => api(form.id ? `${B}/indicadores/${form.id}` : `${B}/indicadores`, { method: form.id ? 'PUT' : 'POST', body: corpo() }), setErro, () => { setForm(null); carregar() })
  const testar = () => tentar(async () => setTeste(await api(`${B}/indicadores/testar`, { body: { formula: form.formula, inicio: f.inicio, fim: f.fim } })), setErro)
  const abrir = (i: any) => tentar(async () => {
    setDet(await api(`${B}/indicadores/${i.id}/rastreio?inicio=${f.inicio}&fim=${f.fim}`))
    setHist(await api<any[]>(`${B}/indicadores/${i.id}/historico?meses=6`).catch(() => null))
  }, setErro)
  const excluir = async (i: any) => (await confirmar(`Excluir o indicador ${i.codigo}?`)) && tentar(() => api(`${B}/indicadores/${i.id}`, { method: 'DELETE' }), setErro, carregar)
  return <>
    <div className="topo"><h1>Indicadores, metas e desvios</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button onClick={() => tentar(() => api(`${B}/indicadores/padrao`, { body: {} }), setErro, carregar)}>Carregar indicadores padrão</button>
      <button className="primario" onClick={() => { setTeste(null); setForm(novo) }}>Novo indicador</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>De<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
      <label>Até<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label>
    </div>
    <div className="tabela"><table>
      <thead><tr><th>Código</th><th>Indicador</th><th>Fórmula</th><th className="num">Valor</th><th className="num">Meta</th><th className="num">Desvio</th><th className="num">Desvio %</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(i => <tr key={i.id} className="clicavel" onClick={() => abrir(i)}>
        <td>{i.codigo}</td><td>{i.nome}{!i.ativo && <span className="muted"> (inativo)</span>}</td><td className="muted">{i.formula}</td>
        <td className="num">{fmt(i.valor, i.unidade)}</td><td className="num">{fmt(i.meta, i.unidade)}</td><td className="num">{fmt(i.desvio, i.unidade)}</td>
        <td className="num">{i.desvio_percentual === null ? '—' : `${num(i.desvio_percentual)}%`}</td><td><Situacao s={i.situacao} /></td>
        <td className="acoes" onClick={e => e.stopPropagation()}><button className="pequeno" onClick={() => { setTeste(null); setForm({ ...i, meta: i.meta ?? '' }) }}>Editar</button>
          <button className="pequeno perigo" onClick={async () => await excluir(i)}>Excluir</button></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum indicador. Use "Carregar indicadores padrão" ou crie um.</div>}</div>

    {form && <Modal titulo={form.id ? `Indicador ${form.codigo}` : 'Novo indicador'} onFechar={() => setForm(null)} largo>
      <h3>Identificação</h3>
      <div className="form">
        <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value.toUpperCase() })} /></label>
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Módulo<select value={form.modulo} onChange={e => setForm({ ...form, modulo: e.target.value })}>{['GERAL', ...Object.keys(MODULOS)].map(m => <option key={m}>{m}</option>)}</select></label>
      </div>
      <h3>Fórmula</h3>
      <div className="form">
        <label className="span4">Fórmula (métricas do catálogo, números, + − * / e abs, min, max)<input value={form.formula} onChange={e => setForm({ ...form, formula: e.target.value })} placeholder="MARGEM_BRUTA / RECEITA_LIQUIDA * 100" /></label>
        <label className="span4">Inserir métrica<select value="" onChange={e => setForm({ ...form, formula: `${form.formula}${form.formula ? ' ' : ''}${e.target.value}` })}>
          <option value="">Escolha…</option>{metricas.map(m => <option key={m.codigo} value={m.codigo} disabled={!m.permitida}>{m.codigo} — {m.nome}{m.posicao ? ' (posição)' : ''}</option>)}</select></label>
      </div>
      <div className="botoes"><button onClick={testar}>Testar fórmula no período</button></div>
      {teste && <div className="aviso">Resultado: {fmt(teste.valor, form.unidade)} — {teste.componentes.map((c: any) => `${c.codigo} = ${fmt(c.valor, c.unidade)}`).join(' · ')}</div>}
      <h3>Meta e desvio</h3>
      <div className="form">
        <label>Unidade<select value={form.unidade} onChange={e => setForm({ ...form, unidade: e.target.value })}>{['MOEDA', 'PERCENTUAL', 'NUMERO', 'DIAS'].map(u => <option key={u}>{u}</option>)}</select></label>
        <label>Meta do período<input type="number" step="0.01" value={form.meta} onChange={e => setForm({ ...form, meta: e.target.value })} /></label>
        <label>Sentido<select value={form.sentido} onChange={e => setForm({ ...form, sentido: e.target.value })}><option value="MAIOR">Maior é melhor</option><option value="MENOR">Menor é melhor</option></select></label>
        <label>Tolerância (%)<input type="number" step="0.1" value={form.tolerancia_percentual} onChange={e => setForm({ ...form, tolerancia_percentual: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={form.exibir_painel} onChange={e => setForm({ ...form, exibir_painel: e.target.checked })} />Exibir no painel executivo</label>
        <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativo</label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}

    {det && <Modal titulo={`${det.codigo} — ${det.nome}`} onFechar={() => { setDet(null); setHist(null) }} largo>
      <div className="cards"><Kpi rotulo="Valor" valor={fmt(det.valor, det.unidade)} /><Kpi rotulo="Meta" valor={fmt(det.meta, det.unidade)} />
        <Kpi rotulo="Desvio" valor={fmt(det.desvio, det.unidade)} sub={<Situacao s={det.situacao} />} alerta={det.situacao === 'CRITICO'} /></div>
      <p className="muted">{det.formula}</p>
      {hist && hist.length > 0 && <><h3>Realizado × meta — últimos meses</h3>
        <Colunas rotulos={hist.map(h => h.competencia.slice(5) + '/' + h.competencia.slice(2, 4))} valores={hist.map(h => h.valor)} unidade={det.unidade} meta={det.meta} altura={180} /></>}
      {det.rastreio.map((r: any) => <div key={r.metrica}><h3>{r.nome}: {fmt(r.valor, r.unidade)}</h3><TabelaDocumentos docs={r.documentos.slice(0, 50)} unidade={r.unidade} /></div>)}
    </Modal>}
  </>
}

// ---- construtor de relatórios (ERP-0385) ---------------------------------------------------------------------

const TIPOS_REL: Record<string, string> = { CONSULTA: 'Consulta (construtor)', AGING: 'Aging', MARGEM: 'Margem', FLUXO: 'Projeção de caixa', INDICADORES: 'Indicadores', EXECUTIVO: 'Painel executivo' }
const OPERADORES = ['=', '!=', 'in', 'contem', '>', '>=', '<', '<=']

function ResultadoRelatorio({ r }: { r: any }) {
  const medida = r.colunas.find((c: any) => c.tipo === 'moeda' || c.tipo === 'numero')
  const texto = r.colunas.find((c: any) => c.tipo === 'texto')
  return <>
    <p className="muted">{r.subtitulo}{r.truncado ? ' — resultado limitado' : ''}</p>
    {medida && texto && r.linhas.length > 1 && <div className="card" style={{ marginBottom: 12 }}>
      <BarrasH itens={r.linhas.map((l: any) => ({ rotulo: String(l[texto.chave] ?? '—'), valor: l[medida.chave] }))} unidade={medida.tipo === 'moeda' ? 'MOEDA' : 'NUMERO'} /></div>}
    <div className="tabela"><table>
      <thead><tr>{r.colunas.map((c: any) => <th key={c.chave} className={c.tipo !== 'texto' && c.tipo !== 'data' ? 'num' : ''}>{c.rotulo}</th>)}</tr></thead>
      <tbody>{r.linhas.map((l: any, i: number) => <tr key={i}>{r.colunas.map((c: any) => <td key={c.chave} className={c.tipo !== 'texto' && c.tipo !== 'data' ? 'num' : ''}>
        {c.tipo === 'moeda' ? brl(l[c.chave]) : c.tipo === 'numero' ? fmt(l[c.chave]) : c.tipo === 'data' ? dataBR(l[c.chave]) : String(l[c.chave] ?? '')}</td>)}</tr>)}</tbody>
      {r.totais && <tfoot><tr>{r.colunas.map((c: any, i: number) => <th key={c.chave} className="num">{r.totais[c.chave] !== undefined ? (c.tipo === 'moeda' ? brl(r.totais[c.chave]) : fmt(r.totais[c.chave])) : i === 0 ? 'Total' : ''}</th>)}</tr></tfoot>}
    </table>{r.linhas.length === 0 && <div className="vazio">Sem linhas.</div>}</div>
  </>
}

export function ConstrutorRelatorios() {
  const [lista, setLista] = useState<any[]>([])
  const [datasets, setDatasets] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [res, setRes] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/relatorios`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  useEffect(() => { api<any[]>(`${B}/datasets`).then(setDatasets).catch(() => undefined) }, [])
  const ds = datasets.find(d => d.chave === form?.dataset)
  const novo = { nome: '', tipo: 'CONSULTA', dataset: datasets[0]?.chave ?? '', campos: [], metricas: [], filtros: [], ordenacao: '', limite_linhas: 1000, periodo: 'MES_ATUAL', data_de: null, data_ate: null, parametros: {}, exportacao_autorizada: true, compartilhado: false }
  const corpo = () => ({ ...form, ordenacao: form.ordenacao || null, data_de: form.data_de || null, data_ate: form.data_ate || null })
  const alternar = (k: 'campos' | 'metricas', v: string) => setForm({ ...form, [k]: form[k].includes(v) ? form[k].filter((x: string) => x !== v) : [...form[k], v] })
  const setFiltro = (i: number, k: string, v: any) => setForm({ ...form, filtros: form.filtros.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
  const previa = () => tentar(async () => setRes(await api(`${B}/relatorios/previa`, { body: corpo() })), setErro)
  const salvar = () => tentar(() => api(form.id ? `${B}/relatorios/${form.id}` : `${B}/relatorios`, { method: form.id ? 'PUT' : 'POST', body: corpo() }), setErro, () => { setForm(null); carregar() })
  const executar = (r: any) => tentar(async () => { setForm(null); setRes({ ...(await api(`${B}/relatorios/${r.id}/executar`, { body: {} })), id: r.id, exportar: r.exportacao_autorizada }) }, setErro)
  const exportar = (id: number, formato: string) => tentar(() => baixar(`${B}/relatorios/${id}/exportar?formato=${formato}`, { method: 'POST' }), setErro)
  const excluir = async (r: any) => (await confirmar(`Excluir o relatório ${r.nome}?`)) && tentar(() => api(`${B}/relatorios/${r.id}`, { method: 'DELETE' }), setErro, carregar)
  return <>
    <div className="topo"><h1>Construtor de relatórios</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => { setRes(null); setForm(novo) }}>Novo relatório</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table>
      <thead><tr><th>Nome</th><th>Tipo</th><th>Dataset</th><th>Período</th><th>Exportação</th><th>Compartilhado</th><th></th></tr></thead>
      <tbody>{lista.map(r => <tr key={r.id}><td>{r.nome}</td><td>{TIPOS_REL[r.tipo]}</td><td>{datasets.find(d => d.chave === r.dataset)?.nome ?? r.dataset ?? '—'}</td>
        <td>{PERIODOS.find(p => p[0] === r.periodo)?.[1] ?? r.periodo}</td><td>{r.exportacao_autorizada ? 'Autorizada' : 'Bloqueada'}</td><td>{r.compartilhado ? 'Sim' : 'Não'}</td>
        <td className="acoes"><button className="pequeno primario" onClick={() => executar(r)}>Executar</button>
          {r.tipo === 'CONSULTA' && <button className="pequeno" onClick={() => { setRes(null); setForm({ ...r, ordenacao: r.ordenacao ?? '' }) }}>Editar</button>}
          <button className="pequeno perigo" onClick={async () => await excluir(r)}>Excluir</button></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum relatório salvo. Relatórios prontos (aging, margem, caixa) são salvos nas próprias telas.</div>}</div>
    {res && !form && <div className="card" style={{ marginTop: 12 }}><div className="topo"><h2>{res.titulo}</h2>
      {res.id && res.exportar && <div className="botoes" style={{ marginTop: 0 }}>{['xlsx', 'pdf', 'csv'].map(x => <button key={x} className="pequeno" onClick={() => exportar(res.id, x)}>{x.toUpperCase()}</button>)}</div>}</div>
      <ResultadoRelatorio r={res} /></div>}

    {form && <Modal titulo={form.id ? `Relatório: ${form.nome}` : 'Novo relatório'} onFechar={() => setForm(null)} largo>
      <h3>Identificação e dataset</h3>
      <div className="form">
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Dataset<select value={form.dataset} onChange={e => setForm({ ...form, dataset: e.target.value, campos: [], metricas: [], filtros: [], ordenacao: '' })}>
          {datasets.map(d => <option key={d.chave} value={d.chave}>{d.nome}</option>)}</select></label>
        <label>Período<SelPeriodo value={form.periodo} personalizado onChange={v => setForm({ ...form, periodo: v })} /></label>
        {form.periodo === 'PERSONALIZADO' && <><label>De<input type="date" value={form.data_de ?? ''} onChange={e => setForm({ ...form, data_de: e.target.value })} /></label>
          <label>Até<input type="date" value={form.data_ate ?? ''} onChange={e => setForm({ ...form, data_ate: e.target.value })} /></label></>}
      </div>
      {ds && <>
        <h3>Campos (agrupamentos)</h3>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>{ds.dimensoes.map((d: any) => <label key={d.chave} className="check"><input type="checkbox" checked={form.campos.includes(d.chave)} onChange={() => alternar('campos', d.chave)} />{d.rotulo}</label>)}</div>
        <h3>Métricas</h3>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>{ds.medidas.map((m: any) => <label key={m.chave} className="check"><input type="checkbox" checked={form.metricas.includes(m.chave)} onChange={() => alternar('metricas', m.chave)} />{m.rotulo}</label>)}</div>
        <h3>Filtros</h3>
        <div className="tabela"><table><thead><tr><th>Campo</th><th>Operador</th><th>Valor (lista: separe com ;)</th><th>Tipo</th><th></th></tr></thead>
          <tbody>{form.filtros.map((x: any, i: number) => <tr key={i}>
            <td><select value={x.campo} onChange={e => setFiltro(i, 'campo', e.target.value)}>{ds.dimensoes.map((d: any) => <option key={d.chave} value={d.chave}>{d.rotulo}</option>)}</select></td>
            <td><select value={x.operador} onChange={e => setFiltro(i, 'operador', e.target.value)}>{OPERADORES.map(o => <option key={o}>{o}</option>)}</select></td>
            <td><input value={x.valor} onChange={e => setFiltro(i, 'valor', e.target.value)} /></td>
            <td><select value={x.tipo} onChange={e => setFiltro(i, 'tipo', e.target.value)}>{['TEXTO', 'NUMERO', 'DATA'].map(t => <option key={t}>{t}</option>)}</select></td>
            <td><button className="pequeno" onClick={() => setForm({ ...form, filtros: form.filtros.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, filtros: [...form.filtros, { campo: ds.dimensoes[0].chave, operador: '=', valor: '', tipo: 'TEXTO' }] })}>Adicionar filtro</button></div>
        <h3>Ordenação, limite e publicação</h3>
        <div className="form">
          <label>Ordenar por<select value={form.ordenacao.replace('-', '')} onChange={e => setForm({ ...form, ordenacao: e.target.value ? (form.ordenacao.startsWith('-') ? '-' : '') + e.target.value : '' })}>
            <option value="">Agrupamento</option>{[...form.campos, ...form.metricas].map((c: string) => <option key={c} value={c}>{[...ds.dimensoes, ...ds.medidas].find((x: any) => x.chave === c)?.rotulo}</option>)}</select></label>
          <label>Direção<select value={form.ordenacao.startsWith('-') ? 'desc' : 'asc'} onChange={e => setForm({ ...form, ordenacao: form.ordenacao ? (e.target.value === 'desc' ? '-' : '') + form.ordenacao.replace('-', '') : '' })}><option value="asc">Crescente</option><option value="desc">Decrescente</option></select></label>
          <label>Limite de linhas<input type="number" value={form.limite_linhas} onChange={e => setForm({ ...form, limite_linhas: Number(e.target.value) })} /></label>
          <label className="check"><input type="checkbox" checked={form.exportacao_autorizada} onChange={e => setForm({ ...form, exportacao_autorizada: e.target.checked })} />Exportação autorizada</label>
          <label className="check"><input type="checkbox" checked={form.compartilhado} onChange={e => setForm({ ...form, compartilhado: e.target.checked })} />Compartilhar com a coligada</label>
        </div>
      </>}
      <div className="botoes"><button onClick={previa}>Pré-visualizar</button><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
      {res && <ResultadoRelatorio r={res} />}
    </Modal>}
  </>
}

/** Botão "salvar como modelo" das telas de relatório pronto (vira relatório agendável). */
function SalvarModelo({ tipo, parametros, setErro }: { tipo: string; parametros: any; setErro: (m: string) => void }) {
  const [ok, setOk] = useState('')
  const salvar = async () => {
    const nome = await pedir('Nome do modelo de relatório')
    if (nome) tentar(() => api(`${B}/relatorios`, { body: { nome, tipo, periodo: 'MES_ATUAL', parametros, exportacao_autorizada: true } }), setErro, () => setOk(`Modelo "${nome}" salvo — agende em Relatórios agendados.`))
  }
  return <>{ok && <span className="muted">{ok}</span>}<button onClick={salvar}>Salvar como modelo</button></>
}

// ---- dashboards configuráveis (ERP-0388) ---------------------------------------------------------------------

const TIPOS_GRAF: Record<string, string> = { NUMERO: 'Número', BARRAS: 'Colunas', LINHA: 'Linha', MEDIDOR: 'Medidor', TABELA: 'Tabela' }

function CardDash({ c }: { c: any }) {
  if (c.erro) return <div className="erro">{c.erro}</div>
  if (c.tipo_grafico === 'MEDIDOR') return <Medidor valor={c.valor} meta={c.meta} unidade={c.unidade} situacao={c.situacao} />
  if (c.serie) {
    const rot = c.serie.map((p: any) => p.competencia.slice(5) + '/' + p.competencia.slice(2, 4))
    const metas = c.serie.map((p: any) => p.meta ?? null)
    if (c.tipo_grafico === 'BARRAS') return <Colunas rotulos={rot} valores={c.serie.map((p: any) => p.valor)} unidade={c.unidade} meta={metas.find((m: any) => m !== null)} altura={170} />
    const series: Serie[] = [{ nome: 'Realizado', cor: COR1, valores: c.serie.map((p: any) => p.valor) }]
    if (metas.some((m: any) => m !== null)) series.push({ nome: 'Meta', cor: COR2, valores: metas, tracejada: true })
    return <Linhas rotulos={rot} series={series} unidade={c.unidade} />
  }
  if (c.relatorio) {
    const r = c.relatorio, txt = r.colunas.find((x: any) => x.tipo === 'texto'), med = r.colunas.find((x: any) => x.tipo === 'moeda' || x.tipo === 'numero')
    if (c.tipo_grafico === 'BARRAS' && txt && med) return <BarrasH itens={r.linhas.map((l: any) => ({ rotulo: String(l[txt.chave] ?? '—'), valor: l[med.chave] }))} unidade={med.tipo === 'moeda' ? 'MOEDA' : 'NUMERO'} max={8} />
    return <ResultadoRelatorio r={{ ...r, linhas: r.linhas.slice(0, 10) }} />
  }
  if (c.documentos) return <div className="tabela"><table><tbody>{c.documentos.slice(0, 8).map((d: any, i: number) => <tr key={i}><td>{d.documento}</td><td>{d.parceiro ?? ''}</td><td className="num">{brl(d.valor)}</td></tr>)}</tbody></table></div>
  return <div className="kpi"><div className="valor">{fmt(c.valor, c.unidade)}</div>{c.situacao && <div className="variacao">meta {fmt(c.meta, c.unidade)} · <Situacao s={c.situacao} /></div>}</div>
}

export function Dashboards() {
  const [lista, setLista] = useState<any[]>([])
  const [atual, setAtual] = useState<number | null>(null)
  const [dados, setDados] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [metricas, setMetricas] = useState<any[]>([])
  const [kpis, setKpis] = useState<any[]>([])
  const [rels, setRels] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/dashboards`).then(l => { setLista(l); setAtual(a => a ?? l[0]?.id ?? null) }).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  useEffect(() => {
    api<any[]>(`${B}/metricas`).then(setMetricas).catch(() => undefined)
    api<any[]>(`${B}/indicadores`).then(setKpis).catch(() => undefined)
    api<any[]>(`${B}/relatorios`).then(setRels).catch(() => undefined)
  }, [])
  const dash = lista.find(d => d.id === atual)
  const atualizar = useCallback(() => { if (atual) api(`${B}/dashboards/${atual}/dados`).then(setDados).catch(e => setErro(e.message)) }, [atual])
  useEffect(atualizar, [atualizar])
  useEffect(() => {
    const ms: Record<string, number> = { '5MIN': 300000, '15MIN': 900000, HORA: 3600000 }
    const t = dash && ms[dash.periodicidade_atualizacao]
    if (!t) return
    const id = window.setInterval(atualizar, t)
    return () => window.clearInterval(id)
  }, [dash, atualizar])
  const novo = { nome: '', fonte_dados: 'MISTA', layout: 3, periodicidade_atualizacao: 'MANUAL', periodo: 'MES_ATUAL', compartilhamento: 'PRIVADO', perfis: [], cards: [{ titulo: 'Faturamento', tipo_grafico: 'NUMERO', metrica: 'FATURAMENTO', filtros: {}, posicao: 1, largura: 1 }] }
  const setCard = (i: number, k: string, v: any) => setForm({ ...form, cards: form.cards.map((c: any, j: number) => j === i ? { ...c, [k]: v } : c) })
  const salvar = () => tentar(async () => {
    const r: any = await api(form.id ? `${B}/dashboards/${form.id}` : `${B}/dashboards`, { method: form.id ? 'PUT' : 'POST', body: form })
    setAtual(r.id)
  }, setErro, () => { setForm(null); carregar(); atualizar() })
  const excluir = async () => dash && (await confirmar(`Excluir o dashboard ${dash.nome}?`)) && tentar(() => api(`${B}/dashboards/${dash.id}`, { method: 'DELETE' }), setErro, () => { setAtual(null); setDados(null); carregar() })
  return <>
    <div className="topo"><h1>Dashboards</h1><div className="botoes" style={{ marginTop: 0 }}>
      <select value={atual ?? ''} onChange={e => setAtual(Number(e.target.value) || null)}><option value="">Escolha…</option>{lista.map(d => <option key={d.id} value={d.id}>{d.nome}{d.meu ? '' : ' (compartilhado)'}</option>)}</select>
      {dash && <button onClick={atualizar}>Atualizar</button>}
      {dash?.meu && <><button onClick={() => setForm(dash)}>Editar</button><button className="perigo" onClick={excluir}>Excluir</button></>}
      <button className="primario" onClick={() => setForm(novo)}>Novo dashboard</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    {dados && dash && <>
      <p className="muted">Período {dataBR(dados.inicio)} a {dataBR(dados.fim)} · atualizado às {String(dados.atualizado_em).slice(11, 16)} · atualização {dash.periodicidade_atualizacao.toLowerCase()}</p>
      <div className="bi-grade" style={{ gridTemplateColumns: `repeat(${dash.layout}, minmax(0, 1fr))` }}>
        {dados.cards.map((c: any) => <div key={c.id} className="card" style={{ gridColumn: `span ${Math.min(c.largura, dash.layout)}` }}>
          <div className="rotulo muted" style={{ marginBottom: 6 }}>{c.titulo}</div><CardDash c={c} /></div>)}
      </div></>}
    {!dados && lista.length === 0 && <div className="vazio">Nenhum dashboard. Crie o primeiro com os widgets de métricas, indicadores ou relatórios.</div>}

    {form && <Modal titulo={form.id ? `Dashboard: ${form.nome}` : 'Novo dashboard'} onFechar={() => setForm(null)} largo>
      <h3>Identificação</h3>
      <div className="form">
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Fonte de dados<select value={form.fonte_dados} onChange={e => setForm({ ...form, fonte_dados: e.target.value })}><option value="MISTA">Métricas e indicadores</option><option value="METRICAS">Métricas</option><option value="INDICADORES">Indicadores</option></select></label>
        <label>Layout (colunas)<select value={form.layout} onChange={e => setForm({ ...form, layout: Number(e.target.value) })}>{[1, 2, 3, 4].map(n => <option key={n}>{n}</option>)}</select></label>
        <label>Período<SelPeriodo value={form.periodo} onChange={v => setForm({ ...form, periodo: v })} /></label>
        <label>Atualização<select value={form.periodicidade_atualizacao} onChange={e => setForm({ ...form, periodicidade_atualizacao: e.target.value })}>{[['MANUAL', 'Manual'], ['5MIN', 'A cada 5 min'], ['15MIN', 'A cada 15 min'], ['HORA', 'De hora em hora']].map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Compartilhamento<select value={form.compartilhamento} onChange={e => setForm({ ...form, compartilhamento: e.target.value })}><option value="PRIVADO">Só eu</option><option value="COLIGADA">Toda a coligada</option><option value="PERFIS">Perfis</option></select></label>
        {form.compartilhamento === 'PERFIS' && <label>Perfis (ids, separados por vírgula)<input value={form.perfis.join(',')} onChange={e => setForm({ ...form, perfis: e.target.value.split(',').map(Number).filter(Boolean) })} /></label>}
      </div>
      <h3>Widgets</h3>
      <div className="tabela"><table><thead><tr><th>Posição</th><th>Título</th><th>Gráfico</th><th>Métrica</th><th>Largura</th><th>Meses</th><th></th></tr></thead>
        <tbody>{form.cards.map((c: any, i: number) => <tr key={i}>
          <td><input type="number" style={{ width: 60 }} value={c.posicao} onChange={e => setCard(i, 'posicao', Number(e.target.value))} /></td>
          <td><input value={c.titulo} onChange={e => setCard(i, 'titulo', e.target.value)} /></td>
          <td><select value={c.tipo_grafico} onChange={e => setCard(i, 'tipo_grafico', e.target.value)}>{Object.entries(TIPOS_GRAF).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
          <td><select value={c.metrica} onChange={e => setCard(i, 'metrica', e.target.value)}>
            <optgroup label="Métricas">{metricas.filter(m => m.permitida).map(m => <option key={m.codigo} value={m.codigo}>{m.nome}{m.posicao ? ' (posição)' : ''}</option>)}</optgroup>
            <optgroup label="Indicadores">{kpis.map(k => <option key={k.id} value={`KPI:${k.codigo}`}>{k.codigo} — {k.nome}</option>)}</optgroup>
            <optgroup label="Relatórios">{rels.map(r => <option key={r.id} value={`REL:${r.id}`}>{r.nome}</option>)}</optgroup></select></td>
          <td><input type="number" style={{ width: 50 }} value={c.largura} onChange={e => setCard(i, 'largura', Number(e.target.value))} /></td>
          <td><input type="number" style={{ width: 50 }} value={c.filtros?.meses ?? 6} onChange={e => setCard(i, 'filtros', { ...c.filtros, meses: Number(e.target.value) })} /></td>
          <td><button className="pequeno" onClick={() => setForm({ ...form, cards: form.cards.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>)}</tbody></table></div>
      <div className="botoes"><button onClick={() => setForm({ ...form, cards: [...form.cards, { titulo: 'Novo widget', tipo_grafico: 'NUMERO', metrica: 'FATURAMENTO', filtros: {}, posicao: Math.max(0, ...form.cards.map((c: any) => c.posicao)) + 1, largura: 1 }] })}>Adicionar widget</button></div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}
  </>
}

// ---- aging (ERP-0389) ----------------------------------------------------------------------------------------

export function AgingBI() {
  const [f, setF] = useState({ tipo: 'RECEBER', data_corte: hoje(), faixas: '30,60,90,180', encargos: true })
  const [d, setD] = useState<any | null>(null)
  const [ficha, setFicha] = useState<number | null>(null)
  const [faixa, setFaixa] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`${B}/aging?tipo=${f.tipo}&data_corte=${f.data_corte}&faixas=${encodeURIComponent(f.faixas)}&encargos=${f.encargos}`).then(r => { setErro(''); setD(r) }).catch(e => setErro(e.message))
  }, [f])
  useEffect(carregar, [carregar])
  const titulos = (d?.titulos ?? []).filter((t: any) => !faixa || t.faixa === faixa)
  return <>
    <div className="topo"><h1>Aging gerencial</h1><div className="botoes" style={{ marginTop: 0 }}><SalvarModelo tipo="AGING" parametros={{ tipo: f.tipo, faixas: f.faixas.split(',').map(Number), encargos: f.encargos }} setErro={setErro} /></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>Carteira<select value={f.tipo} onChange={e => setF({ ...f, tipo: e.target.value })}><option value="RECEBER">A receber</option><option value="PAGAR">A pagar</option></select></label>
      <label>Data de corte<input type="date" value={f.data_corte} onChange={e => setF({ ...f, data_corte: e.target.value })} /></label>
      <label>Faixas de atraso (dias)<input value={f.faixas} onChange={e => setF({ ...f, faixas: e.target.value })} /></label>
      <label className="check"><input type="checkbox" checked={f.encargos} onChange={e => setF({ ...f, encargos: e.target.checked })} />Calcular encargos</label>
    </div>
    {d && <>
      <div className="cards">
        <Kpi rotulo="Saldo principal" valor={brl(d.totais.saldo_principal)} />
        <Kpi rotulo="Juros + multa" valor={brl(d.totais.juros + d.totais.multa)} />
        <Kpi rotulo="Descontos" valor={brl(d.totais.descontos)} />
        <Kpi rotulo="Saldo atualizado" valor={brl(d.totais.saldo_atualizado)} />
        <Kpi rotulo="Vencido" valor={`${num(d.percentual_vencido)}%`} alerta={d.percentual_vencido > 20} />
      </div>
      <div className="card" style={{ marginBottom: 12 }}><h2>Saldo por faixa</h2>
        <BarrasH itens={d.faixas.map((x: any) => ({ rotulo: `${x.faixa} (${x.quantidade})`, valor: x.saldo }))} unidade="MOEDA" /></div>
      <div className="abas">{['', ...d.faixas.map((x: any) => x.faixa)].map(x => <button key={x} className={faixa === x ? 'ativa' : ''} onClick={() => setFaixa(x)}>{x || 'Todos'}</button>)}</div>
      <div className="tabela"><table>
        <thead><tr><th>Título</th><th>Parceiro</th><th>Vencimento</th><th className="num">Atraso</th><th>Faixa</th><th className="num">Saldo</th><th className="num">Juros</th><th className="num">Multa</th><th className="num">Desconto</th><th className="num">Atualizado</th></tr></thead>
        <tbody>{titulos.map((t: any) => <tr key={t.id} className="clicavel" onClick={() => setFicha(t.id)}>
          <td>{t.documento}</td><td>{t.parceiro}</td><td>{dataBR(t.vencimento)}</td><td className="num">{t.atraso}</td><td>{t.faixa}</td>
          <td className="num">{brl(t.saldo)}</td><td className="num">{brl(t.juros)}</td><td className="num">{brl(t.multa)}</td><td className="num">{brl(t.desconto)}</td><td className="num">{brl(t.saldo_atualizado)}</td></tr>)}</tbody>
      </table>{titulos.length === 0 && <div className="vazio">Nenhum título com saldo na data de corte.</div>}</div>
    </>}
    {ficha && <TituloFicha id={ficha} onFechar={() => setFicha(null)} />}
  </>
}

// ---- margem e rentabilidade (ERP-0390) -----------------------------------------------------------------------

export function MargemBI() {
  const [f, setF] = useState<any>({ inicio: inicioMes(), fim: hoje(), agrupar: 'SKU', canal_id: '', marca_id: '' })
  const [aux, setAux] = useState<any>({ canais: [], marcas: [] })
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${B}/margem/filtros`).then(setAux).catch(() => undefined) }, [])
  const carregar = useCallback(() => {
    const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== '') as [string, string][])
    api(`${B}/margem?${p}`).then(r => { setErro(''); setD(r) }).catch(e => setErro(e.message))
  }, [f])
  useEffect(carregar, [carregar])
  const t = d?.totais
  return <>
    <div className="topo"><h1>Margem e rentabilidade</h1><div className="botoes" style={{ marginTop: 0 }}><SalvarModelo tipo="MARGEM" parametros={{ agrupar: f.agrupar }} setErro={setErro} /></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>De<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
      <label>Até<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label>
      <label>Agrupar por<select value={f.agrupar} onChange={e => setF({ ...f, agrupar: e.target.value })}>{[['SKU', 'SKU'], ['MARCA', 'Marca'], ['CANAL', 'Canal'], ['VENDEDOR', 'Vendedor'], ['CLIENTE', 'Cliente'], ['NOTA', 'Nota']].map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label>Canal<select value={f.canal_id} onChange={e => setF({ ...f, canal_id: e.target.value })}><option value="">Todos</option>{aux.canais.map((c: any) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
      <label>Marca<select value={f.marca_id} onChange={e => setF({ ...f, marca_id: e.target.value })}><option value="">Todas</option>{aux.marcas.map((c: any) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
    </div>
    {t && <>
      <div className="cards">
        <Kpi rotulo="Receita líquida" valor={brl(t.receita_liquida)} sub={`impostos ${brl(t.impostos)}`} />
        <Kpi rotulo="CMV" valor={brl(t.cmv)} />
        <Kpi rotulo="Frete" valor={brl(t.frete)} />
        <Kpi rotulo="Comissões" valor={brl(t.comissoes)} />
        <Kpi rotulo="Margem de contribuição" valor={brl(t.margem_contribuicao)} sub={t.margem_percentual === null ? '' : `${num(t.margem_percentual)}% da receita líquida`} alerta={t.margem_contribuicao < 0} />
      </div>
      <div className="card" style={{ marginBottom: 12 }}><h2>Margem de contribuição por {f.agrupar.toLowerCase()}</h2>
        <BarrasH itens={d.grupos.map((g: any) => ({ rotulo: g.rotulo, valor: g.margem_contribuicao }))} unidade="MOEDA" /></div>
      <div className="tabela"><table>
        <thead><tr><th>{f.agrupar}</th><th className="num">Receita líquida</th><th className="num">Impostos</th><th className="num">CMV</th><th className="num">Frete</th><th className="num">Comissões</th><th className="num">Margem</th><th className="num">%</th></tr></thead>
        <tbody>{d.grupos.map((g: any) => <tr key={g.chave}><td>{g.rotulo}</td><td className="num">{brl(g.receita_liquida)}</td><td className="num">{brl(g.impostos)}</td><td className="num">{brl(g.cmv)}</td>
          <td className="num">{brl(g.frete)}</td><td className="num">{brl(g.comissoes)}</td><td className="num">{brl(g.margem_contribuicao)}</td><td className="num">{g.margem_percentual === null ? '—' : num(g.margem_percentual)}</td></tr>)}</tbody>
      </table></div>
      <h2 style={{ marginTop: 16 }}>Itens</h2>
      <div className="tabela"><table>
        <thead><tr><th>Venda</th><th>Data</th><th>SKU</th><th>Cliente</th><th className="num">Receita</th><th className="num">Custo</th><th className="num">Comissão</th><th className="num">Margem</th></tr></thead>
        <tbody>{d.itens.slice(0, 300).map((i: any, k: number) => <tr key={k}><td><Link to={i.link}>{i.venda}</Link></td><td>{dataBR(i.data)}</td><td>{i.sku} {i.produto}</td><td>{i.cliente}</td>
          <td className="num">{brl(i.receita)}</td><td className="num">{brl(i.custo)}</td><td className="num">{brl(i.comissao)}{i.comissao_estimada ? '*' : ''}</td><td className="num">{brl(i.margem)}</td></tr>)}</tbody>
      </table>{d.itens.length === 0 && <div className="vazio">Nenhuma venda no período.</div>}</div>
      <p className="muted">* comissão estimada pelo percentual do vendedor (sem apuração no comercial). Frete destacado na nota tratado como custo de entrega.</p>
    </>}
  </>
}

// ---- projeção de fluxo de caixa (ERP-0391) -------------------------------------------------------------------

export function FluxoBI() {
  const [f, setF] = useState<any>({ horizonte_dias: 30, cenario: 'REALISTA', probabilidade_recebimento: '', saldo_minimo: 0, conta_bancaria_id: '', incluir_pedidos: true, incluir_recorrentes: true })
  const [contas, setContas] = useState<any[]>([])
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>('/financeiro/contas').then(setContas).catch(() => undefined) }, [])
  const projetar = useCallback(() => tentar(async () => setD(await api(`${B}/fluxo/projecao`, { body: {
    ...f, probabilidade_recebimento: f.probabilidade_recebimento === '' ? null : Number(f.probabilidade_recebimento),
    conta_bancaria_id: f.conta_bancaria_id ? Number(f.conta_bancaria_id) : null, saldo_minimo: Number(f.saldo_minimo || 0) } })), setErro), [f])
  useEffect(() => { projetar() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  return <>
    <div className="topo"><h1>Projeção de fluxo de caixa</h1><div className="botoes" style={{ marginTop: 0 }}><SalvarModelo tipo="FLUXO" parametros={{ horizonte_dias: f.horizonte_dias, cenario: f.cenario, saldo_minimo: f.saldo_minimo }} setErro={setErro} /></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>Horizonte (dias)<input type="number" value={f.horizonte_dias} onChange={e => setF({ ...f, horizonte_dias: Number(e.target.value) })} /></label>
      <label>Cenário<select value={f.cenario} onChange={e => setF({ ...f, cenario: e.target.value })}><option value="OTIMISTA">Otimista</option><option value="REALISTA">Realista</option><option value="PESSIMISTA">Pessimista</option></select></label>
      <label>Prob. recebimento (%)<input type="number" placeholder="pelo cenário" value={f.probabilidade_recebimento} onChange={e => setF({ ...f, probabilidade_recebimento: e.target.value })} /></label>
      <label>Saldo mínimo<input type="number" value={f.saldo_minimo} onChange={e => setF({ ...f, saldo_minimo: e.target.value })} /></label>
      <label>Conta<select value={f.conta_bancaria_id} onChange={e => setF({ ...f, conta_bancaria_id: e.target.value })}><option value="">Todas as contas</option>{contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
      <label className="check"><input type="checkbox" checked={f.incluir_pedidos} onChange={e => setF({ ...f, incluir_pedidos: e.target.checked })} />Pedidos</label>
      <label className="check"><input type="checkbox" checked={f.incluir_recorrentes} onChange={e => setF({ ...f, incluir_recorrentes: e.target.checked })} />Recorrências</label>
      <button className="primario" onClick={projetar}>Projetar</button>
    </div>
    {d && <>
      <div className="cards">
        <Kpi rotulo="Saldo inicial" valor={brl(d.saldo_inicial)} sub={d.contas.length > 2 ? `${d.contas.length} contas` : d.contas.join(', ')} />
        <Kpi rotulo="Entradas previstas" valor={brl(d.entradas)} sub={`${num(d.probabilidade_recebimento)}% de probabilidade (inadimplência atual ${num(d.inadimplencia_atual)}%)`} />
        <Kpi rotulo="Saídas previstas" valor={brl(d.saidas)} />
        <Kpi rotulo="Saldo final" valor={brl(d.saldo_final)} alerta={d.saldo_final < d.saldo_minimo} />
        <Kpi rotulo="Menor saldo" valor={brl(d.menor_saldo)} sub={`em ${dataBR(d.dia_menor_saldo)}`} alerta={d.alertas.length > 0} />
      </div>
      {d.alertas.length > 0 && <div className="aviso">Saldo abaixo do mínimo em {d.alertas.length} dia(s), o primeiro em {dataBR(d.alertas[0].dia)} (falta {brl(d.alertas[0].falta)}).</div>}
      <div className="card" style={{ marginBottom: 12 }}><h2>Saldo projetado</h2>
        <Linhas rotulos={d.dias.map((x: any) => dataBR(x.dia).slice(0, 5))} series={[{ nome: 'Saldo', cor: COR1, valores: d.dias.map((x: any) => x.saldo) },
          ...(d.saldo_minimo ? [{ nome: 'Saldo mínimo', cor: COR2, valores: d.dias.map(() => d.saldo_minimo), tracejada: true }] : [])]} unidade="MOEDA" /></div>
      <div className="tabela"><table>
        <thead><tr><th>Dia</th><th className="num">Entradas (bruto)</th><th className="num">Entradas (prob.)</th><th className="num">Saídas</th><th className="num">Saldo</th></tr></thead>
        <tbody>{d.dias.map((x: any) => <tr key={x.dia} className={x.abaixo_minimo ? 'alerta' : ''}><td>{dataBR(x.dia)}</td><td className="num">{brl(x.entradas_brutas)}</td>
          <td className="num">{brl(x.entradas)}</td><td className="num">{brl(x.saidas)}</td><td className="num">{brl(x.saldo)}</td></tr>)}</tbody>
      </table></div>
      <h2 style={{ marginTop: 16 }}>Títulos previstos no horizonte</h2>
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>Título</th><th>Parceiro</th><th>Previsão</th><th className="num">Saldo</th></tr></thead>
        <tbody>{d.titulos_previstos.map((t: any) => <tr key={t.id}><td>{t.tipo}</td><td><Link to={t.link}>{t.documento}</Link></td><td>{t.parceiro}</td><td>{dataBR(t.previsao)}</td><td className="num">{brl(t.saldo)}</td></tr>)}</tbody></table></div>
    </>}
  </>
}

// ---- previsão estatística (ERP-0392) -------------------------------------------------------------------------

const METODOS: Record<string, string> = { MEDIA_MOVEL: 'Média móvel (3 meses)', TENDENCIA_LINEAR: 'Tendência linear', SAZONAL: 'Tendência + sazonalidade mensal' }

export function Previsoes() {
  const [lista, setLista] = useState<any[]>([])
  const [metricas, setMetricas] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/previsoes`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  useEffect(() => { api<any[]>(`${B}/metricas`).then(m => setMetricas(m.filter(x => !x.posicao && x.permitida))).catch(() => undefined) }, [])
  const novo = { nome: '', variavel_alvo: 'FATURAMENTO', metodo: 'TENDENCIA_LINEAR', janela_treinamento: 12, horizonte: 3, confianca: 95, premissas: '' }
  const salvar = () => tentar(async () => setDet(await api(form.id ? `${B}/previsoes/${form.id}` : `${B}/previsoes`, { method: form.id ? 'PUT' : 'POST', body: form })), setErro, () => { setForm(null); carregar() })
  const abrir = (id: number) => tentar(async () => setDet(await api(`${B}/previsoes/${id}`)), setErro)
  const recalcular = () => tentar(async () => setDet(await api(`${B}/previsoes/${det.id}/recalcular`, { body: {} })), setErro, carregar)
  const excluir = async (p: any) => (await confirmar(`Excluir a previsão ${p.nome}?`)) && tentar(() => api(`${B}/previsoes/${p.id}`, { method: 'DELETE' }), setErro, carregar)
  const pts = det?.pontos ?? []
  return <>
    <div className="topo"><h1>Previsão estatística</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Nova previsão</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table>
      <thead><tr><th>Nome</th><th>Variável</th><th>Método</th><th className="num">Janela</th><th className="num">Horizonte</th><th className="num">MAPE</th><th>Versão dos dados</th><th></th></tr></thead>
      <tbody>{lista.map(p => <tr key={p.id} className="clicavel" onClick={() => abrir(p.id)}><td>{p.nome}</td><td>{p.variavel_nome}</td><td>{METODOS[p.metodo]}</td>
        <td className="num">{p.janela_treinamento} m</td><td className="num">{p.horizonte} m</td><td className="num">{p.mape === null ? '—' : `${num(p.mape)}%`}</td>
        <td>{dataBR(p.dataset_versao)} {String(p.dataset_versao ?? '').slice(11, 16)}</td>
        <td className="acoes" onClick={e => e.stopPropagation()}><button className="pequeno" onClick={() => setForm(p)}>Editar</button><button className="pequeno perigo" onClick={async () => await excluir(p)}>Excluir</button></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhuma previsão.</div>}</div>

    {form && <Modal titulo={form.id ? `Previsão: ${form.nome}` : 'Nova previsão'} onFechar={() => setForm(null)}>
      <div className="form">
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label className="span2">Variável alvo<select value={form.variavel_alvo} onChange={e => setForm({ ...form, variavel_alvo: e.target.value })}>{metricas.map(m => <option key={m.codigo} value={m.codigo}>{m.nome}</option>)}</select></label>
        <label className="span2">Método<select value={form.metodo} onChange={e => setForm({ ...form, metodo: e.target.value })}>{Object.entries(METODOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Janela de treino (meses)<input type="number" value={form.janela_treinamento} onChange={e => setForm({ ...form, janela_treinamento: Number(e.target.value) })} /></label>
        <label>Horizonte (meses)<input type="number" value={form.horizonte} onChange={e => setForm({ ...form, horizonte: Number(e.target.value) })} /></label>
        <label>Confiança<select value={form.confianca} onChange={e => setForm({ ...form, confianca: Number(e.target.value) })}>{[80, 90, 95].map(c => <option key={c} value={c}>{c}%</option>)}</select></label>
        <label className="span4">Premissas<textarea value={form.premissas ?? ''} onChange={e => setForm({ ...form, premissas: e.target.value })} /></label>
      </div>
      <p className="muted">Média móvel exige 3 meses de histórico; tendência linear, 4; sazonal, 13. O mês corrente (incompleto) fica fora do treino.</p>
      <div className="botoes"><button className="primario" onClick={salvar}>Calcular e salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}

    {det && <Modal titulo={`${det.nome} — ${det.variavel_nome}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Método" valor={METODOS[det.metodo]} /><Kpi rotulo="Meses usados" valor={det.periodos_usados} />
        <Kpi rotulo="MAPE (validação)" valor={det.mape === null ? '—' : `${num(det.mape)}%`} sub={det.validacao} /><Kpi rotulo="Confiança" valor={`${det.confianca}%`} /></div>
      <Linhas rotulos={pts.map((p: any) => p.competencia.slice(5) + '/' + p.competencia.slice(2, 4))} unidade="MOEDA"
        series={[{ nome: 'Realizado', cor: COR1, valores: pts.map((p: any) => p.tipo === 'HISTORICO' ? p.valor : null) },
          { nome: 'Modelo e previsão', cor: COR2, tracejada: true, valores: pts.map((p: any) => p.tipo === 'PREVISTO' ? p.valor : p.ajustado) }]}
        faixa={pts.map((p: any) => p.tipo === 'PREVISTO' ? { inf: p.inferior, sup: p.superior } : null)} />
      <div className="tabela"><table><thead><tr><th>Competência</th><th>Tipo</th><th className="num">Valor</th><th className="num">Modelo</th><th className="num">Intervalo inferior</th><th className="num">Superior</th></tr></thead>
        <tbody>{pts.map((p: any) => <tr key={p.competencia}><td>{p.competencia}</td><td>{p.tipo === 'PREVISTO' ? 'Previsto' : 'Histórico'}</td><td className="num">{brl(p.valor)}</td>
          <td className="num">{p.ajustado === null ? '—' : brl(p.ajustado)}</td><td className="num">{p.inferior === null ? '' : brl(p.inferior)}</td><td className="num">{p.superior === null ? '' : brl(p.superior)}</td></tr>)}</tbody></table></div>
      {det.acuracia.length > 0 && <><h3>Previsto × realizado</h3><div className="tabela"><table><thead><tr><th>Competência</th><th className="num">Previsto</th><th className="num">Realizado</th><th className="num">Desvio</th><th>No intervalo?</th></tr></thead>
        <tbody>{det.acuracia.map((a: any) => <tr key={a.competencia}><td>{a.competencia}</td><td className="num">{brl(a.previsto)}</td><td className="num">{brl(a.realizado)}</td><td className="num">{brl(a.desvio)}</td><td>{a.dentro_intervalo ? 'Sim' : 'Não'}</td></tr>)}</tbody></table></div></>}
      <p className="muted">Parâmetros: {Object.entries(det.parametros).filter(([k]) => k !== 'efeito_mensal').map(([k, v]) => `${k} = ${v}`).join(' · ')}{det.premissas ? ` — Premissas: ${det.premissas}` : ''}</p>
      <div className="botoes"><button onClick={recalcular}>Recalcular com os dados atuais</button></div>
    </Modal>}
  </>
}

// ---- detecção de anomalias (ERP-0393) ------------------------------------------------------------------------

export function Anomalias() {
  const usuarios = useUsuarios()
  const [regras, setRegras] = useState<any[]>([])
  const [alertas, setAlertas] = useState<any[]>([])
  const [estado, setEstado] = useState('ABERTO')
  const [form, setForm] = useState<any | null>(null)
  const [decidir, setDecidir] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/anomalias/regras`).then(setRegras).catch(e => setErro(e.message))
    api<any[]>(`${B}/anomalias${estado ? `?estado=${estado}` : ''}`).then(setAlertas).catch(e => setErro(e.message))
  }, [estado])
  useEffect(carregar, [carregar])
  const novo = { nome: '', processo: 'PAGAMENTOS', metodo: 'ZSCORE', limite_sensibilidade: 3, janela_dias: 90, responsavel_id: usuarios[0]?.id ?? null, ativa: true }
  const salvar = () => tentar(() => api(form.id ? `${B}/anomalias/regras/${form.id}` : `${B}/anomalias/regras`, { method: form.id ? 'PUT' : 'POST', body: form }), setErro, () => { setForm(null); carregar() })
  const executar = (r: any) => tentar(async () => { const x: any = await api(`${B}/anomalias/regras/${r.id}/executar`, { body: {} }); setMsg(`${r.nome}: ${x.analisados} documento(s) analisado(s), ${x.novos} novo(s) alerta(s).`) }, setErro, carregar)
  const revisar = (a: any) => tentar(() => api(`${B}/anomalias/${a.id}/revisar`, { body: {} }), setErro, carregar)
  const salvarDecisao = () => tentar(() => api(`${B}/anomalias/${decidir.id}/decidir`, { body: { decisao: decidir.decisao, justificativa: decidir.justificativa } }), setErro, () => { setDecidir(null); carregar() })
  return <>
    <div className="topo"><h1>Detecção de anomalias</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Nova regra</button></div></div>
    {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
    <h2>Regras</h2>
    <div className="tabela"><table>
      <thead><tr><th>Regra</th><th>Processo</th><th>Método</th><th className="num">Sensibilidade</th><th className="num">Janela</th><th>Responsável</th><th className="num">Em aberto</th><th>Última execução</th><th></th></tr></thead>
      <tbody>{regras.map(r => <tr key={r.id}><td>{r.nome}{!r.ativa && <span className="muted"> (inativa)</span>}</td><td>{r.processo}</td><td>{r.metodo === 'ZSCORE' ? 'Valor atípico (z-score)' : 'Duplicidade'}</td>
        <td className="num">{r.metodo === 'ZSCORE' ? `${num(r.limite_sensibilidade, 1)} σ` : `${r.limite_sensibilidade} dia(s)`}</td><td className="num">{r.janela_dias} d</td>
        <td>{usuarios.find(u => u.id === r.responsavel_id)?.nome ?? r.responsavel_id}</td><td className="num">{r.alertas_abertos}</td><td>{dataBR(r.ultima_execucao)}</td>
        <td className="acoes"><button className="pequeno primario" onClick={() => executar(r)}>Executar</button><button className="pequeno" onClick={() => setForm(r)}>Editar</button></td></tr>)}</tbody>
    </table>{regras.length === 0 && <div className="vazio">Nenhuma regra.</div>}</div>
    <div className="topo" style={{ marginTop: 16 }}><h2>Alertas</h2>
      <select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todos</option><option value="ABERTO">Abertos</option><option value="EM_REVISAO">Em revisão</option><option value="ENCERRADO">Encerrados</option></select></div>
    <div className="tabela"><table>
      <thead><tr><th>Documento</th><th>Parceiro</th><th>Data</th><th className="num">Valor</th><th className="num">Score</th><th>Motivo</th><th>Situação</th><th>Decisão</th><th></th></tr></thead>
      <tbody>{alertas.map(a => <tr key={a.id}><td><Link to={a.link}>{a.documento}</Link></td><td>{a.parceiro}</td><td>{dataBR(a.data_documento)}</td><td className="num">{brl(a.valor)}</td>
        <td className="num">{num(a.score)}</td><td title={a.explicacao}>{a.motivo === 'DUPLICIDADE' ? 'Duplicidade' : 'Valor atípico'}<div className="muted" style={{ whiteSpace: 'normal', maxWidth: 320 }}>{a.explicacao}</div></td>
        <td><Situacao s={a.estado} /></td><td>{a.decisao ?? '—'}</td>
        <td className="acoes">{a.estado === 'ABERTO' && <button className="pequeno" onClick={() => revisar(a)}>Revisar</button>}
          {a.estado !== 'ENCERRADO' && <button className="pequeno primario" onClick={() => setDecidir({ ...a, decisao: 'PROCEDENTE', justificativa: '' })}>Decidir</button>}</td></tr>)}</tbody>
    </table>{alertas.length === 0 && <div className="vazio">Nenhum alerta.</div>}</div>

    {form && <Modal titulo={form.id ? `Regra: ${form.nome}` : 'Nova regra de anomalia'} onFechar={() => setForm(null)}>
      <div className="form">
        <label className="span2">Modelo/regra<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Processo<select value={form.processo} onChange={e => setForm({ ...form, processo: e.target.value })}>{['PAGAMENTOS', 'RECEBIMENTOS', 'VENDAS', 'COMPRAS'].map(p => <option key={p}>{p}</option>)}</select></label>
        <label>Método<select value={form.metodo} onChange={e => setForm({ ...form, metodo: e.target.value })}><option value="ZSCORE">Valor atípico (z-score)</option><option value="DUPLICIDADE">Duplicidade</option></select></label>
        <label>{form.metodo === 'ZSCORE' ? 'Sensibilidade (desvios-padrão)' : 'Distância máxima (dias)'}<input type="number" step="0.1" value={form.limite_sensibilidade} onChange={e => setForm({ ...form, limite_sensibilidade: e.target.value })} /></label>
        <label>Janela (dias)<input type="number" value={form.janela_dias} onChange={e => setForm({ ...form, janela_dias: Number(e.target.value) })} /></label>
        <label className="span2">Responsável pela revisão<select value={form.responsavel_id ?? ''} onChange={e => setForm({ ...form, responsavel_id: Number(e.target.value) })}>{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={form.ativa} onChange={e => setForm({ ...form, ativa: e.target.checked })} />Ativa</label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}
    {decidir && <Modal titulo={`Decidir: ${decidir.documento}`} onFechar={() => setDecidir(null)} estreito>
      <p className="muted">{decidir.explicacao}</p>
      <div className="form">
        <label className="span4">Decisão<select value={decidir.decisao} onChange={e => setDecidir({ ...decidir, decisao: e.target.value })}><option value="PROCEDENTE">Procedente (anomalia confirmada)</option><option value="IMPROCEDENTE">Improcedente (documento legítimo)</option></select></label>
        <label className="span4">Justificativa<textarea value={decidir.justificativa} onChange={e => setDecidir({ ...decidir, justificativa: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvarDecisao}>Encerrar alerta</button><button onClick={() => setDecidir(null)}>Cancelar</button></div>
    </Modal>}
  </>
}

// ---- alertas gerenciais (ERP-0394) ---------------------------------------------------------------------------

export function AlertasGerenciais() {
  const usuarios = useUsuarios()
  const [lista, setLista] = useState<any[]>([])
  const [notifs, setNotifs] = useState<any[]>([])
  const [metricas, setMetricas] = useState<any[]>([])
  const [kpis, setKpis] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/alertas`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/alertas/notificacoes`).then(setNotifs).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  useEffect(() => {
    api<any[]>(`${B}/metricas`).then(m => setMetricas(m.filter(x => x.permitida))).catch(() => undefined)
    api<any[]>(`${B}/indicadores`).then(setKpis).catch(() => undefined)
  }, [])
  const [revisao, setRevisao] = useState<any[]>([])
  useEffect(() => { api<any[]>(`${B}/alertas/revisao-limiar`).then(setRevisao).catch(() => setRevisao([])) }, [notifs])
  const nomeRef = (r: string) => r.startsWith('KPI:') ? kpis.find(k => `KPI:${k.codigo}` === r)?.nome ?? r : metricas.find(m => m.codigo === r)?.nome ?? r
  const novo = { evento: '', indicador: 'RECEBER_VENCIDO', operador: '>', valor_limite: 0, janela_avaliacao: 'MES_ATUAL', destinatarios: [], canal: 'SISTEMA', escalonar_para_id: null, escalonar_apos_horas: 0, ativo: true }
  const salvar = () => tentar(() => api(form.id ? `${B}/alertas/${form.id}` : `${B}/alertas`, { method: form.id ? 'PUT' : 'POST', body: { ...form, valor_limite: Number(form.valor_limite) } }), setErro, () => { setForm(null); carregar() })
  const avaliar = (a: any) => tentar(() => api(`${B}/alertas/${a.id}/avaliar`, { body: {} }), setErro, carregar)
  const reconhecer = (n: any) => tentar(() => api(`${B}/alertas/notificacoes/${n.id}/reconhecer`, { body: {} }), setErro, carregar)
  const falsoPositivo = async (n: any) => { // claude-2 — V10 pacote E (V10-BI-03)
    const m = await pedirTexto('Por que este alerta é um falso positivo? (encerra o alerta e a tarefa ligada; vira insumo para revisar o limite)')
    if (m) tentar(() => api(`${B}/alertas/notificacoes/${n.id}/falso-positivo`, { body: { motivo: m } }), setErro, carregar)
  }
  return <>
    <div className="topo"><h1>Alertas gerenciais</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Novo alerta</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table>
      <thead><tr><th>Evento</th><th>Indicador</th><th>Gatilho</th><th>Janela</th><th className="num">Último valor</th><th>Avaliado em</th><th className="num">Disparos</th><th></th></tr></thead>
      <tbody>{lista.map(a => <tr key={a.id}><td>{a.evento}{!a.ativo && <span className="muted"> (inativo)</span>}</td><td>{nomeRef(a.indicador)}</td><td>{a.operador} {num(a.valor_limite)}</td>
        <td>{PERIODOS.find(p => p[0] === a.janela_avaliacao)?.[1]}</td><td className="num">{a.ultimo_valor === null ? '—' : num(a.ultimo_valor)}</td>
        <td>{dataBR(a.ultima_avaliacao)} {String(a.ultima_avaliacao ?? '').slice(11, 16)}</td><td className="num">{a.disparos}</td>
        <td className="acoes"><button className="pequeno primario" onClick={() => avaliar(a)}>Avaliar agora</button><button className="pequeno" onClick={() => setForm(a)}>Editar</button></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum alerta. O agendador avalia os alertas ativos a cada 15 minutos.</div>}</div>
    {revisao.length > 0 && <div className="aviso">Alertas com falsos positivos repetidos, candidatos a ajustar o limite: {revisao.map(r => `${r.evento} (${r.falsos_positivos} falsos, limite ${num(r.limite)})`).join('; ')}.</div>}
    <h2 style={{ marginTop: 16 }}>Notificações</h2>
    <div className="tabela"><table>
      <thead><tr><th>Data</th><th>Evento</th><th>Indicador</th><th className="num">Valor observado</th><th className="num">Limite</th><th>Situação</th><th>Escalonado</th><th></th></tr></thead>
      <tbody>{notifs.map(n => <tr key={n.id}><td>{dataBR(n.data)} {String(n.data).slice(11, 16)}</td><td>{n.evento}</td><td>{nomeRef(n.indicador)}</td>
        <td className="num">{num(n.valor_observado)}</td><td className="num">{num(n.valor_limite)}</td><td><Situacao s={n.status} /></td><td>{n.escalonado ? 'Sim' : 'Não'}</td>
        <td className="acoes">{n.status === 'DISPARADO' && <button className="pequeno" onClick={() => reconhecer(n)}>Reconhecer</button>}
          {n.status !== 'RESOLVIDO' && <button className="pequeno" onClick={() => falsoPositivo(n)}>Falso positivo</button>}{n.falso_positivo && <span className="muted">falso positivo</span>}</td></tr>)}</tbody>
    </table>{notifs.length === 0 && <div className="vazio">Nenhuma notificação.</div>}</div>

    {form && <Modal titulo={form.id ? `Alerta: ${form.evento}` : 'Novo alerta'} onFechar={() => setForm(null)} largo>
      <h3>Gatilho</h3>
      <div className="form">
        <label className="span2">Evento<input value={form.evento} onChange={e => setForm({ ...form, evento: e.target.value })} /></label>
        <label className="span2">Indicador<select value={form.indicador} onChange={e => setForm({ ...form, indicador: e.target.value })}>
          <optgroup label="Métricas">{metricas.map(m => <option key={m.codigo} value={m.codigo}>{m.nome}</option>)}</optgroup>
          <optgroup label="Indicadores">{kpis.map(k => <option key={k.id} value={`KPI:${k.codigo}`}>{k.codigo} — {k.nome}</option>)}</optgroup></select></label>
        <label>Operador<select value={form.operador} onChange={e => setForm({ ...form, operador: e.target.value })}>{['>', '>=', '<', '<=', '=', '!='].map(o => <option key={o}>{o}</option>)}</select></label>
        <label>Valor limite<input type="number" step="0.01" value={form.valor_limite} onChange={e => setForm({ ...form, valor_limite: e.target.value })} /></label>
        <label>Janela de avaliação<SelPeriodo value={form.janela_avaliacao} onChange={v => setForm({ ...form, janela_avaliacao: v })} /></label>
        <label>Canal<select value={form.canal} onChange={e => setForm({ ...form, canal: e.target.value })}><option value="SISTEMA">Aviso no sistema</option><option value="EMAIL">Sistema + e-mail (com SMTP)</option></select></label>
      </div>
      <h3>Destinatários e escalonamento</h3>
      <Destinatarios usuarios={usuarios} value={form.destinatarios} onChange={v => setForm({ ...form, destinatarios: v })} />
      <div className="form">
        <label className="span2">Escalonar para<select value={form.escalonar_para_id ?? ''} onChange={e => setForm({ ...form, escalonar_para_id: e.target.value ? Number(e.target.value) : null })}><option value="">Não escalonar</option>{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
        <label>Após (horas sem reconhecimento)<input type="number" value={form.escalonar_apos_horas} onChange={e => setForm({ ...form, escalonar_apos_horas: Number(e.target.value) })} /></label>
        <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativo</label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}
  </>
}

// ---- relatórios agendados (ERP-0395) -------------------------------------------------------------------------

const DIAS_SEMANA = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado']
const FUSOS = ['America/Sao_Paulo', 'America/Bahia', 'America/Fortaleza', 'America/Recife', 'America/Belem', 'America/Manaus', 'America/Cuiaba', 'America/Porto_Velho', 'America/Boa_Vista', 'America/Rio_Branco', 'America/Noronha', 'UTC']

export function RelatoriosAgendados() {
  const usuarios = useUsuarios()
  const [params] = useSearchParams()
  const [lista, setLista] = useState<any[]>([])
  const [execs, setExecs] = useState<any[]>([])
  const [rels, setRels] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const destaque = Number(params.get('execucao')) || null
  const carregar = useCallback(() => {
    api<any[]>(`${B}/agendamentos`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/execucoes`).then(setExecs).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  useEffect(() => { api<any[]>(`${B}/relatorios`).then(r => setRels(r.filter(x => x.exportacao_autorizada))).catch(() => undefined) }, [])
  const novo = { relatorio_id: rels[0]?.id ?? null, nome: '', destinatarios: [], formato: 'xlsx', periodicidade: 'DIARIA', horario: '07:00', dia_semana: 1, dia_mes: 1, cron: '', fuso: 'America/Sao_Paulo', validade_link_dias: 7, ativo: true }
  const editar = (a: any) => { const [m, h] = a.cron.split(' '); setForm({ ...a, horario: `${h.padStart(2, '0')}:${m.padStart(2, '0')}`, dia_semana: Number(a.cron.split(' ')[4]) || 1, dia_mes: Number(a.cron.split(' ')[2]) || 1 }) }
  const salvar = () => tentar(() => api(form.id ? `${B}/agendamentos/${form.id}` : `${B}/agendamentos`, { method: form.id ? 'PUT' : 'POST', body: { ...form, cron: form.cron || null } }), setErro, () => { setForm(null); carregar() })
  const executar = (a: any) => tentar(() => api(`${B}/agendamentos/${a.id}/executar`, { body: {} }), setErro, carregar)
  const excluir = async (a: any) => (await confirmar(`Excluir o agendamento ${a.nome}? As execuções ficam no histórico.`)) && tentar(() => api(`${B}/agendamentos/${a.id}`, { method: 'DELETE' }), setErro, carregar)
  const baixarArq = (e: any) => tentar(() => baixar(e.url_protegida), setErro)
  return <>
    <div className="topo"><h1>Relatórios agendados</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Novo agendamento</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table>
      <thead><tr><th>Agendamento</th><th>Relatório</th><th>Formato</th><th>Cron</th><th>Fuso</th><th className="num">Destinatários</th><th>Próxima</th><th>Última</th><th></th></tr></thead>
      <tbody>{lista.map(a => <tr key={a.id}><td>{a.nome}{!a.ativo && <span className="muted"> (inativo)</span>}</td><td>{a.relatorio}</td><td>{a.formato.toUpperCase()}</td><td><code>{a.cron}</code></td><td>{a.fuso}</td>
        <td className="num">{a.destinatarios.length}</td><td>{dataBR(a.proxima_execucao)} {String(a.proxima_execucao ?? '').slice(11, 16)}</td><td>{dataBR(a.ultima_execucao)} {String(a.ultima_execucao ?? '').slice(11, 16)}</td>
        <td className="acoes"><button className="pequeno primario" onClick={() => executar(a)}>Executar agora</button><button className="pequeno" onClick={() => editar(a)}>Editar</button><button className="pequeno perigo" onClick={async () => await excluir(a)}>Excluir</button></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum agendamento. Salve um relatório no construtor ou um modelo nas telas de aging, margem e caixa.</div>}</div>
    <h2 style={{ marginTop: 16 }}>Execuções</h2>
    <div className="tabela"><table>
      <thead><tr><th>Data</th><th>Origem</th><th>Situação</th><th className="num">Linhas</th><th>Arquivo</th><th>Link expira</th><th className="num">Avisados</th><th>Mensagem</th><th></th></tr></thead>
      <tbody>{execs.map(e => <tr key={e.id} className={destaque === e.id ? 'alerta' : ''}><td>{dataBR(e.data)} {String(e.data).slice(11, 16)}</td><td>{e.origem}</td><td><Situacao s={e.status} /></td>
        <td className="num">{e.linhas}</td><td>{e.nome_arquivo ?? '—'}</td><td>{e.expira_em ? `${dataBR(e.expira_em)}${e.expirado ? ' (expirado)' : ''}` : '—'}</td><td className="num">{e.notificados}</td><td className="muted">{e.mensagem}</td>
        <td>{e.url_protegida && !e.expirado && <button className="pequeno" onClick={() => baixarArq(e)}>Baixar</button>}</td></tr>)}</tbody>
    </table>{execs.length === 0 && <div className="vazio">Nenhuma execução.</div>}</div>

    {form && <Modal titulo={form.id ? `Agendamento: ${form.nome}` : 'Novo agendamento'} onFechar={() => setForm(null)} largo>
      <h3>Relatório</h3>
      <div className="form">
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label className="span2">Modelo de relatório<select value={form.relatorio_id ?? ''} onChange={e => setForm({ ...form, relatorio_id: Number(e.target.value) })}>{rels.map(r => <option key={r.id} value={r.id}>{r.nome} ({TIPOS_REL[r.tipo]})</option>)}</select></label>
        <label>Formato<select value={form.formato} onChange={e => setForm({ ...form, formato: e.target.value })}>{['xlsx', 'pdf', 'csv'].map(x => <option key={x} value={x}>{x.toUpperCase()}</option>)}</select></label>
        <label>Validade do link (dias)<input type="number" value={form.validade_link_dias} onChange={e => setForm({ ...form, validade_link_dias: Number(e.target.value) })} /></label>
      </div>
      <h3>Periodicidade</h3>
      <div className="form">
        <label>Periodicidade<select value={form.periodicidade} onChange={e => setForm({ ...form, periodicidade: e.target.value })}><option value="DIARIA">Diária</option><option value="SEMANAL">Semanal</option><option value="MENSAL">Mensal</option><option value="CRON">Expressão cron</option></select></label>
        {form.periodicidade === 'CRON' ? <label className="span2">Cron (min hora dia mês dia-semana)<input value={form.cron ?? ''} placeholder="0 7 * * 1-5" onChange={e => setForm({ ...form, cron: e.target.value })} /></label>
          : <label>Horário<input type="time" value={form.horario} onChange={e => setForm({ ...form, horario: e.target.value })} /></label>}
        {form.periodicidade === 'SEMANAL' && <label>Dia da semana<select value={form.dia_semana} onChange={e => setForm({ ...form, dia_semana: Number(e.target.value) })}>{DIAS_SEMANA.map((d, i) => <option key={i} value={i}>{d}</option>)}</select></label>}
        {form.periodicidade === 'MENSAL' && <label>Dia do mês<input type="number" min={1} max={28} value={form.dia_mes} onChange={e => setForm({ ...form, dia_mes: Number(e.target.value) })} /></label>}
        <label>Fuso<select value={form.fuso} onChange={e => setForm({ ...form, fuso: e.target.value })}>{FUSOS.map(x => <option key={x}>{x}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativo</label>
      </div>
      <h3>Destinatários autorizados</h3>
      <Destinatarios usuarios={usuarios} value={form.destinatarios} onChange={v => setForm({ ...form, destinatarios: v })} />
      <p className="muted">Cada destinatário precisa de acesso à coligada e permissão de consulta em Relatórios agendados; o arquivo só é baixado por eles, com login e dentro da validade do link.</p>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}
  </>
}

// ---- auditoria de dados (ERP-0396) ---------------------------------------------------------------------------

export function AuditoriaDados() {
  const [regras, setRegras] = useState<any[]>([])
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any>({ entidade: 'TITULOS', regra: 'SALDO_TITULO', data_de: '', data_ate: '', severidade: 'MEDIA' })
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/auditorias`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  useEffect(() => { api<any[]>(`${B}/auditoria/regras`).then(setRegras).catch(() => undefined) }, [])
  const ent = regras.find(r => r.entidade === form.entidade)
  const executar = () => tentar(async () => setDet(await api(`${B}/auditorias`, { body: { ...form, data_de: form.data_de || null, data_ate: form.data_ate || null } })), setErro, carregar)
  const abrir = (id: number) => tentar(async () => setDet(await api(`${B}/auditorias/${id}`)), setErro)
  const tratar = async (i: any) => { const obs = await pedir('Como foi tratada a inconsistência?'); if (obs) tentar(() => api(`${B}/inconsistencias/${i.id}/tratar`, { body: { observacao: obs } }), setErro, () => { abrir(det.id); carregar() }) }
  return <>
    <div className="topo"><h1>Auditoria de dados</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="card" style={{ marginBottom: 12 }}>
      <div className="filtros" style={{ marginBottom: 0 }}>
        <label>Entidade<select value={form.entidade} onChange={e => { const r = regras.find(x => x.entidade === e.target.value); setForm({ ...form, entidade: e.target.value, regra: r?.regras[0]?.codigo ?? '' }) }}>
          {regras.map(r => <option key={r.entidade} value={r.entidade} disabled={!r.permitida}>{r.entidade}</option>)}</select></label>
        <label>Regra de integridade<select value={form.regra} onChange={e => setForm({ ...form, regra: e.target.value })}>{ent?.regras.map((r: any) => <option key={r.codigo} value={r.codigo}>{r.descricao}</option>)}</select></label>
        <label>De<input type="date" value={form.data_de} onChange={e => setForm({ ...form, data_de: e.target.value })} /></label>
        <label>Até<input type="date" value={form.data_ate} onChange={e => setForm({ ...form, data_ate: e.target.value })} /></label>
        <label>Severidade<select value={form.severidade} onChange={e => setForm({ ...form, severidade: e.target.value })}>{['BAIXA', 'MEDIA', 'ALTA', 'CRITICA'].map(s => <option key={s}>{s}</option>)}</select></label>
        <button className="primario" onClick={executar}>Executar auditoria</button>
      </div>
    </div>
    <div className="tabela"><table>
      <thead><tr><th>Lido em</th><th>Entidade</th><th>Regra</th><th>Severidade</th><th className="num">Analisados</th><th className="num">Inválidos</th><th className="num">Divergência</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(a => <tr key={a.id} className="clicavel" onClick={() => abrir(a.id)}><td>{dataBR(a.origem_dataset)} {String(a.origem_dataset).slice(11, 16)}</td><td>{a.entidade}</td><td>{a.descricao}</td>
        <td><Situacao s={a.severidade} /></td><td className="num">{a.registros_analisados}</td><td className="num">{a.registros_invalidos}</td><td className="num">{brl(a.divergencia_monetaria)}</td><td><Situacao s={a.estado} /></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhuma auditoria executada.</div>}</div>

    {det && <Modal titulo={`${det.entidade} — ${det.descricao}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Registros analisados" valor={det.registros_analisados} /><Kpi rotulo="Inválidos" valor={det.registros_invalidos} alerta={det.registros_invalidos > 0} />
        <Kpi rotulo="Divergência monetária" valor={brl(det.divergencia_monetaria)} /><Kpi rotulo="Tratadas" valor={`${det.tratadas} de ${det.registros_invalidos}`} /></div>
      <div className="tabela"><table>
        <thead><tr><th>Documento</th><th>Campo</th><th>Encontrado</th><th>Esperado</th><th className="num">Diferença</th><th>Tratamento</th><th></th></tr></thead>
        <tbody>{det.inconsistencias.map((i: any) => <tr key={i.id}><td>{i.link ? <Link to={i.link}>{i.documento}</Link> : i.documento}</td><td>{i.campo}</td><td>{i.encontrado}</td><td>{i.esperado}</td>
          <td className="num">{brl(i.diferenca)}</td><td>{i.tratada ? i.observacao : '—'}</td><td>{!i.tratada && <button className="pequeno" onClick={() => tratar(i)}>Tratar</button>}</td></tr>)}</tbody>
      </table>{det.inconsistencias.length === 0 && <div className="vazio">Nenhuma inconsistência encontrada.</div>}</div>
    </Modal>}
  </>
}
