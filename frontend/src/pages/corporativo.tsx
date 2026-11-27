import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, getToken, hoje, MESES } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useLista<T = any>(caminho: string) {
  const [itens, setItens] = useState<T[]>([])
  useEffect(() => { api<T[]>(caminho).then(setItens).catch(() => undefined) }, [caminho])
  return itens
}
const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${['ATIVO', 'ATIVA', 'VIGENTE', 'APROVADA'].includes(s) ? 'FATURADO' : ['INATIVO', 'INATIVA', 'REVOGADA', 'REPROVADA', 'SUBSTITUIDA'].includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
const nomeColigada = (cols: any[], id: number) => cols.find(c => c.id === id)?.razao_social ?? id

// ---- Grupo econômico (ERP-0001) ------------------------------------------------------------

export function Grupos() {
  const coligadas = useLista('/coligadas')
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [cons, setCons] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/corporativo/grupos').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const integrante = () => ({ coligada_id: null, percentual: 100, entrada: hoje(), saida: '' })
  const salvar = () => tentar(() => api(form.id ? `/corporativo/grupos/${form.id}` : '/corporativo/grupos', {
    method: form.id ? 'PUT' : 'POST', body: { ...form, data_constituicao: form.data_constituicao || null,
      integrantes: form.integrantes.map((i: any) => ({ ...i, percentual: Number(i.percentual), saida: i.saida || null })) } }),
  setErro, () => { setForm(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Grupo econômico</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ codigo: '', razao_social: '', controladora_id: coligadas[0]?.id ?? null, responsavel_legal: '', moeda_funcional: 'BRL', fuso_horario: 'America/Sao_Paulo', segmento: '', data_constituicao: '', consolidacao_ativa: true, regra_intercompany: '', conselho: '', situacao: 'ATIVO', integrantes: [integrante()] })}>Novo grupo</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">O código do grupo é o usado na consolidação contábil. Uma empresa só integra um grupo ativo por período; a participação abaixo de
        100% gera a parcela dos não controladores no consolidado.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Razão social</th><th>Controladora</th><th>Integrantes hoje</th><th>Moeda</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(g => (
          <tr key={g.id}><td>{g.codigo}</td><td>{g.razao_social}</td><td>{nomeColigada(coligadas, g.controladora_id)}</td><td>{g.integrantes_hoje}</td><td>{g.moeda_funcional}</td><td><Situacao s={g.situacao} /></td>
            <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...g, data_constituicao: g.data_constituicao ?? '', integrantes: g.integrantes.map((i: any) => ({ ...i, saida: i.saida ?? '' })) })}>Editar</button>
              {g.consolidacao_ativa && <button className="pequeno primario" onClick={() => tentar(async () => setCons(await api(`/corporativo/grupos/${g.id}/consolidacao?data_base=${hoje()}`)), setErro)}>Consolidar</button>}</td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum grupo cadastrado.</div>}</div>

      {cons && <Modal titulo={`Consolidado ${cons.grupo.codigo} em ${dataBR(hoje())}`} onFechar={() => setCons(null)} largo>
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Total eliminado</div><div className="valor">{brl(cons.total_eliminado)}</div></div>
          <div className="card kpi"><div className="rotulo">Não controladores</div><div className="valor">{brl(cons.total_nao_controladores)}</div></div>
        </div>
        {cons.participacao_nao_controladores.length > 0 && <div className="tabela"><table>
          <thead><tr><th>Empresa</th><th className="num">Participação</th><th className="num">PL</th><th className="num">Não controladores</th></tr></thead>
          <tbody>{cons.participacao_nao_controladores.map((m: any) => <tr key={m.coligada_id}><td>{nomeColigada(coligadas, m.coligada_id)}</td><td className="num">{m.participacao}%</td><td className="num">{brl(m.patrimonio_liquido)}</td><td className="num">{brl(m.nao_controladores)}</td></tr>)}</tbody>
        </table></div>}
        <p className="muted">O balancete consolidado completo está em Contábil → Consolidação.</p>
      </Modal>}

      {form && <Modal titulo={form.id ? `Grupo ${form.codigo}` : 'Novo grupo econômico'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Razão social<input value={form.razao_social} onChange={e => setForm({ ...form, razao_social: e.target.value })} /></label>
          <label className="span2">Controladora<select value={form.controladora_id ?? ''} onChange={e => setForm({ ...form, controladora_id: Number(e.target.value) })}>{coligadas.map(c => <option key={c.id} value={c.id}>{c.razao_social}</option>)}</select></label>
          <label>Responsável legal<input value={form.responsavel_legal ?? ''} onChange={e => setForm({ ...form, responsavel_legal: e.target.value })} /></label>
          <label>Segmento<input value={form.segmento ?? ''} onChange={e => setForm({ ...form, segmento: e.target.value })} /></label>
          <label>Moeda funcional<input value={form.moeda_funcional} maxLength={3} onChange={e => setForm({ ...form, moeda_funcional: e.target.value.toUpperCase() })} /></label>
          <label>Fuso horário<input value={form.fuso_horario} onChange={e => setForm({ ...form, fuso_horario: e.target.value })} /></label>
          <label>Constituição<input type="date" value={form.data_constituicao} onChange={e => setForm({ ...form, data_constituicao: e.target.value })} /></label>
          <label>Situação<select value={form.situacao} onChange={e => setForm({ ...form, situacao: e.target.value })}><option>ATIVO</option><option>INATIVO</option></select></label>
          <label className="span2 check"><input type="checkbox" checked={form.consolidacao_ativa} onChange={e => setForm({ ...form, consolidacao_ativa: e.target.checked })} /> Consolidação ativa</label>
          <label className="span2">Regra intercompany<textarea value={form.regra_intercompany ?? ''} onChange={e => setForm({ ...form, regra_intercompany: e.target.value })} /></label>
          <label className="span2">Conselho administrativo<textarea value={form.conselho ?? ''} onChange={e => setForm({ ...form, conselho: e.target.value })} /></label>
        </div>
        <div className="tabela" style={{ marginTop: 8 }}><table>
          <thead><tr><th>Empresa</th><th className="num">Participação %</th><th>Entrada</th><th>Saída</th><th></th></tr></thead>
          <tbody>{form.integrantes.map((i: any, n: number) => {
            const set = (k: string, v: any) => setForm({ ...form, integrantes: form.integrantes.map((x: any, j: number) => j === n ? { ...x, [k]: v } : x) })
            return <tr key={n}><td><select value={i.coligada_id ?? ''} onChange={e => set('coligada_id', Number(e.target.value))}><option value="">Empresa…</option>{coligadas.map(c => <option key={c.id} value={c.id}>{c.razao_social}</option>)}</select></td>
              <td className="num"><input type="number" step="0.01" value={i.percentual} onChange={e => set('percentual', e.target.value)} /></td>
              <td><input type="date" value={i.entrada} onChange={e => set('entrada', e.target.value)} /></td>
              <td><input type="date" value={i.saida} onChange={e => set('saida', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, integrantes: form.integrantes.filter((_: any, j: number) => j !== n) })}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, integrantes: [...form.integrantes, integrante()] })}>Adicionar empresa</button>
          <button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Unidades de negócio (ERP-0004) e centros de resultado (ERP-0007) ------------------------

export function Unidades() {
  const coligadas = useLista('/coligadas')
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/corporativo/unidades').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const empresa = () => ({ coligada_id: null, percentual_rateio: 100, vigencia_inicio: hoje(), vigencia_fim: '' })
  return (
    <>
      <div className="topo"><h1>Unidades de negócio</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ codigo: '', nome: '', responsavel: '', area_funcional: '', orcamento_anual: '', meta_operacional: '', situacao: 'ATIVA', empresas: [empresa()] })}>Nova unidade</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">A unidade atravessa empresas; o rateio entre as empresas vigentes soma 100%.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Unidade</th><th>Responsável</th><th>Área</th><th className="num">Orçamento anual</th><th>Empresas</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(u => (
          <tr key={u.id}><td>{u.codigo}</td><td>{u.nome}</td><td>{u.responsavel}</td><td>{u.area_funcional}</td><td className="num">{u.orcamento_anual == null ? '—' : brl(u.orcamento_anual)}</td>
            <td>{u.empresas.map((e: any) => `${nomeColigada(coligadas, e.coligada_id)} ${Number(e.percentual_rateio)}%`).join(' · ')}</td><td><Situacao s={u.situacao} /></td>
            <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...u, orcamento_anual: u.orcamento_anual ?? '', empresas: u.empresas.map((e: any) => ({ ...e, vigencia_fim: e.vigencia_fim ?? '' })) })}>Editar</button></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma unidade.</div>}</div>

      {form && <Modal titulo={form.id ? `Unidade ${form.codigo}` : 'Nova unidade de negócio'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label>Responsável<input value={form.responsavel ?? ''} onChange={e => setForm({ ...form, responsavel: e.target.value })} /></label>
          <label>Área funcional<input value={form.area_funcional ?? ''} onChange={e => setForm({ ...form, area_funcional: e.target.value })} /></label>
          <label>Orçamento anual<input type="number" step="0.01" value={form.orcamento_anual} onChange={e => setForm({ ...form, orcamento_anual: e.target.value })} /></label>
          <label>Situação<select value={form.situacao} onChange={e => setForm({ ...form, situacao: e.target.value })}><option>ATIVA</option><option>INATIVA</option></select></label>
          <label className="span4">Meta operacional<input value={form.meta_operacional ?? ''} onChange={e => setForm({ ...form, meta_operacional: e.target.value })} /></label>
        </div>
        <div className="tabela" style={{ marginTop: 8 }}><table>
          <thead><tr><th>Empresa</th><th className="num">Rateio %</th><th>Vigência inicial</th><th>Vigência final</th><th></th></tr></thead>
          <tbody>{form.empresas.map((i: any, n: number) => {
            const set = (k: string, v: any) => setForm({ ...form, empresas: form.empresas.map((x: any, j: number) => j === n ? { ...x, [k]: v } : x) })
            return <tr key={n}><td><select value={i.coligada_id ?? ''} onChange={e => set('coligada_id', Number(e.target.value))}><option value="">Empresa…</option>{coligadas.map(c => <option key={c.id} value={c.id}>{c.razao_social}</option>)}</select></td>
              <td className="num"><input type="number" step="0.01" value={i.percentual_rateio} onChange={e => set('percentual_rateio', e.target.value)} /></td>
              <td><input type="date" value={i.vigencia_inicio} onChange={e => set('vigencia_inicio', e.target.value)} /></td>
              <td><input type="date" value={i.vigencia_fim} onChange={e => set('vigencia_fim', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, empresas: form.empresas.filter((_: any, j: number) => j !== n) })}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, empresas: [...form.empresas, empresa()] })}>Adicionar empresa</button>
          <button className="primario" onClick={() => tentar(() => api(form.id ? `/corporativo/unidades/${form.id}` : '/corporativo/unidades', { method: form.id ? 'PUT' : 'POST', body: {
            ...form, orcamento_anual: form.orcamento_anual === '' ? null : Number(form.orcamento_anual), responsavel: form.responsavel || null, area_funcional: form.area_funcional || null, meta_operacional: form.meta_operacional || null,
            empresas: form.empresas.map((e: any) => ({ ...e, percentual_rateio: Number(e.percentual_rateio), vigencia_fim: e.vigencia_fim || null })) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

export function CentrosResultado() {
  const unidades = useLista('/corporativo/unidades')
  const centros = useLista('/contabil/centros-custo')
  const indicadores = useLista(`/controladoria/indicadores?competencia=${hoje().slice(0, 7)}`)
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [desemp, setDesemp] = useState<Record<number, any>>({})
  const [erro, setErro] = useState('')
  const ano = new Date().getFullYear()
  const carregar = useCallback(() => { api<any[]>('/corporativo/centros-resultado').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const codigo = (l: any[], id: number | null) => l.find(x => x.id === id)?.codigo ?? '—'
  const salvar = () => tentar(() => api(form.id ? `/corporativo/centros-resultado/${form.id}` : '/corporativo/centros-resultado', { method: form.id ? 'PUT' : 'POST', body: {
    ...form, meta_receita: form.meta_receita === '' ? null : Number(form.meta_receita), meta_margem: form.meta_margem === '' ? null : Number(form.meta_margem),
    periodo_inicial: form.periodo_inicial || null, periodo_final: form.periodo_final || null, conta_gerencial: form.conta_gerencial || null,
    indicadores: form.indicadores.filter((i: any) => i.indicador_id).map((i: any) => ({ ...i, meta: Number(i.meta), responsavel: i.responsavel || null })) } }),
  setErro, () => { setForm(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Centros de resultado</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ codigo: '', nome: '', unidade_id: null, pai_id: null, conta_gerencial: '', meta_receita: '', meta_margem: '', periodo_inicial: '', periodo_final: '', ativo: true, centros_custo: [], indicadores: [] })}>Novo centro</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Agrupa centros de custo (cada um em um único centro de resultado), com hierarquia. O desempenho soma a rentabilidade dos centros de custo
        do centro e dos filhos no ano.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Nome</th><th>Unidade</th><th>Superior</th><th>Centros de custo</th><th className="num">Meta receita</th><th className="num">Meta margem</th><th>Desempenho {ano}</th><th></th></tr></thead>
        <tbody>{lista.map(c => {
          const d = desemp[c.id]
          return <tr key={c.id}><td>{c.codigo}</td><td>{c.nome}</td><td>{codigo(unidades, c.unidade_id)}</td><td>{codigo(lista, c.pai_id)}</td>
            <td>{c.centros_custo.map((id: number) => codigo(centros, id)).join(', ')}</td>
            <td className="num">{c.meta_receita == null ? '—' : brl(c.meta_receita)}</td><td className="num">{c.meta_margem == null ? '—' : `${Number(c.meta_margem)}%`}</td>
            <td>{d ? <>{brl(d.receita)}{d.atingimento_receita != null && ` (${d.atingimento_receita.toFixed(0)}% da meta)`} · margem {d.margem_percentual == null ? '—' : `${d.margem_percentual.toFixed(1)}%`}</>
              : <button className="pequeno" onClick={() => tentar(async () => { const r = await api(`/corporativo/centros-resultado/${c.id}/desempenho?ano=${ano}`); setDesemp(x => ({ ...x, [c.id]: r })) }, setErro)}>Calcular</button>}</td>
            <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...c, meta_receita: c.meta_receita ?? '', meta_margem: c.meta_margem ?? '', periodo_inicial: c.periodo_inicial ?? '', periodo_final: c.periodo_final ?? '', conta_gerencial: c.conta_gerencial ?? '' })}>Editar</button></td></tr>
        })}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum centro de resultado.</div>}</div>

      {form && <Modal titulo={form.id ? `Centro ${form.codigo}` : 'Novo centro de resultado'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label>Unidade<select value={form.unidade_id ?? ''} onChange={e => setForm({ ...form, unidade_id: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{unidades.map(u => <option key={u.id} value={u.id}>{u.codigo} {u.nome}</option>)}</select></label>
          <label>Superior<select value={form.pai_id ?? ''} onChange={e => setForm({ ...form, pai_id: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{lista.filter(x => x.id !== form.id).map(x => <option key={x.id} value={x.id}>{x.codigo} {x.nome}</option>)}</select></label>
          <label>Conta gerencial<input value={form.conta_gerencial} onChange={e => setForm({ ...form, conta_gerencial: e.target.value })} /></label>
          <label>Meta de receita (ano)<input type="number" step="0.01" value={form.meta_receita} onChange={e => setForm({ ...form, meta_receita: e.target.value })} /></label>
          <label>Meta de margem (%)<input type="number" step="0.01" value={form.meta_margem} onChange={e => setForm({ ...form, meta_margem: e.target.value })} /></label>
          <label>Período inicial<input type="date" value={form.periodo_inicial} onChange={e => setForm({ ...form, periodo_inicial: e.target.value })} /></label>
          <label>Período final<input type="date" value={form.periodo_final} onChange={e => setForm({ ...form, periodo_final: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativo</label>
          <label className="span4">Centros de custo<select multiple size={5} value={form.centros_custo.map(String)} onChange={e => setForm({ ...form, centros_custo: [...e.target.selectedOptions].map(o => Number(o.value)) })}>
            {centros.map(c => <option key={c.id} value={c.id}>{c.codigo} {c.descricao}</option>)}</select></label>
        </div>
        <div className="tabela" style={{ marginTop: 8 }}><table>
          <thead><tr><th>Indicador</th><th className="num">Meta</th><th>Responsável</th><th></th></tr></thead>
          <tbody>{form.indicadores.map((i: any, n: number) => {
            const set = (k: string, v: any) => setForm({ ...form, indicadores: form.indicadores.map((x: any, j: number) => j === n ? { ...x, [k]: v } : x) })
            return <tr key={n}><td><select value={i.indicador_id ?? ''} onChange={e => set('indicador_id', Number(e.target.value))}><option value="">Indicador…</option>{indicadores.map(x => <option key={x.id} value={x.id}>{x.codigo} {x.nome}</option>)}</select></td>
              <td className="num"><input type="number" step="0.01" value={i.meta} onChange={e => set('meta', e.target.value)} /></td>
              <td><input value={i.responsavel ?? ''} onChange={e => set('responsavel', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, indicadores: form.indicadores.filter((_: any, j: number) => j !== n) })}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, indicadores: [...form.indicadores, { indicador_id: null, meta: '', responsavel: '' }] })}>Adicionar indicador</button>
          <button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Moedas e câmbio (ERP-0008) --------------------------------------------------------------

export function Moedas() {
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<string>('')
  const [cotacoes, setCotacoes] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [cot, setCot] = useState<any | null>(null)
  const [conv, setConv] = useState({ valor: '100', origem: 'USD', destino: 'BRL', data: hoje() })
  const [resultado, setResultado] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/corporativo/moedas').then(l => { setLista(l); setSel(s => s || l[0]?.codigo || '') }).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const carregarCot = useCallback(() => { if (sel) api<any[]>(`/corporativo/cotacoes?moeda=${sel}`).then(setCotacoes).catch(e => setErro(e.message)) }, [sel])
  useEffect(carregarCot, [carregarCot])
  const importar = (arquivo: File) => tentar(async () => {
    const f = new FormData(); f.append('moeda', sel); f.append('arquivo', arquivo)
    const r = await api<any>('/corporativo/cotacoes/importar', { form: f })
    setMsg(`${r.importadas} cotação(ões) importada(s)${r.erros.length ? `; ${r.erros.length} linha(s) com erro: ${r.erros.map((e: any) => `linha ${e.linha}`).join(', ')}` : ''}.`)
  }, setErro, () => { carregar(); carregarCot() })
  return (
    <>
      <div className="topo"><h1>Moedas e câmbio</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ codigo: '', nome: '', simbolo: '', casas_decimais: 2, arredondamento: 'NORMAL', dias_validade_cotacao: 5, ativa: true })}>Nova moeda</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">A conversão usa a cotação do tipo pedido na data ou a mais recente dentro da validade da moeda; sem par direto, usa o inverso ou triangula pelo real.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Moeda</th><th>Símbolo</th><th>Casas</th><th>Arredondamento</th><th>Validade</th><th className="num">Última cotação</th><th></th></tr></thead>
        <tbody>{lista.map(m => (
          <tr key={m.id} className={sel === m.codigo ? 'selecionada' : ''} onClick={() => setSel(m.codigo)} style={{ cursor: 'pointer' }}>
            <td>{m.codigo}</td><td>{m.nome}</td><td>{m.simbolo}</td><td>{m.casas_decimais}</td><td>{m.arredondamento}</td><td>{m.dias_validade_cotacao} dia(s)</td>
            <td className="num">{m.ultima_cotacao ? `${Number(m.ultima_cotacao.valor).toFixed(4)} em ${dataBR(m.ultima_cotacao.data)}` : '—'}</td>
            <td className="acoes" onClick={e => e.stopPropagation()}><button className="pequeno" onClick={() => setForm(m)}>Editar</button></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma moeda.</div>}</div>

      <div className="filtros" style={{ marginTop: 16 }}>
        <label className="campo">Valor<input type="number" value={conv.valor} onChange={e => setConv({ ...conv, valor: e.target.value })} /></label>
        <label className="campo">De<input value={conv.origem} maxLength={3} onChange={e => setConv({ ...conv, origem: e.target.value.toUpperCase() })} /></label>
        <label className="campo">Para<input value={conv.destino} maxLength={3} onChange={e => setConv({ ...conv, destino: e.target.value.toUpperCase() })} /></label>
        <label className="campo">Data<input type="date" value={conv.data} onChange={e => setConv({ ...conv, data: e.target.value })} /></label>
        <button onClick={() => tentar(async () => setResultado(await api(`/corporativo/cambio/converter?${new URLSearchParams(conv)}`)), setErro)}>Converter</button>
        {resultado && <span><strong>{Number(resultado.convertido).toLocaleString('pt-BR', { minimumFractionDigits: 2 })} {resultado.destino}</strong> (taxa {Number(resultado.taxa).toFixed(6)})</span>}
      </div>

      {sel && <>
        <div className="topo" style={{ marginTop: 16 }}><h2>Cotações de {sel}</h2>
          <div className="botoes" style={{ marginTop: 0 }}>
            <button onClick={async () => { const de = await pedirTexto('Buscar PTAX no Bacen desde (AAAA-MM-DD):', hoje().slice(0, 8) + '01'); if (de) tentar(async () => { const r: any = await api(`/corporativo/cotacoes/${sel}/bcb?de=${de}&ate=${hoje()}`, { method: 'POST' }); setMsg(`${r.importadas} dia(s) de PTAX importado(s) do Bacen.`) }, setErro, () => { carregar(); carregarCot() }) }}>Buscar PTAX no Bacen</button>
            <label className="botao">Importar CSV (data;valor)<input type="file" accept=".csv,.txt" hidden onChange={e => e.target.files?.[0] && importar(e.target.files[0])} /></label>
            <button className="primario" onClick={() => setCot({ moeda_origem: sel, moeda_destino: 'BRL', data: hoje(), tipo: 'PTAX', valor: '' })}>Nova cotação</button></div></div>
        <div className="tabela"><table>
          <thead><tr><th>Data</th><th>Par</th><th>Tipo</th><th className="num">Valor</th><th>Fonte</th></tr></thead>
          <tbody>{cotacoes.map(c => <tr key={c.id}><td>{dataBR(c.data)}</td><td>{c.moeda_origem}/{c.moeda_destino}</td><td>{c.tipo}</td><td className="num">{Number(c.valor).toFixed(6)}</td><td>{c.fonte}</td></tr>)}</tbody>
        </table>{cotacoes.length === 0 && <div className="vazio">Sem cotações.</div>}</div>
      </>}

      {form && <Modal titulo={form.id ? `Moeda ${form.codigo}` : 'Nova moeda'} onFechar={() => setForm(null)}>
        <div className="form">
          <label>Código ISO<input value={form.codigo} maxLength={3} disabled={!!form.id} onChange={e => setForm({ ...form, codigo: e.target.value.toUpperCase() })} /></label>
          <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label>Símbolo<input value={form.simbolo} onChange={e => setForm({ ...form, simbolo: e.target.value })} /></label>
          <label>Casas decimais<input type="number" min={0} max={8} value={form.casas_decimais} onChange={e => setForm({ ...form, casas_decimais: Number(e.target.value) })} /></label>
          <label>Arredondamento<select value={form.arredondamento} onChange={e => setForm({ ...form, arredondamento: e.target.value })}><option>NORMAL</option><option>TRUNCAR</option></select></label>
          <label>Validade da cotação (dias)<input type="number" min={0} value={form.dias_validade_cotacao} onChange={e => setForm({ ...form, dias_validade_cotacao: Number(e.target.value) })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativa} onChange={e => setForm({ ...form, ativa: e.target.checked })} /> Ativa</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `/corporativo/moedas/${form.id}` : '/corporativo/moedas', { method: form.id ? 'PUT' : 'POST', body: form }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}

      {cot && <Modal titulo={`Cotação de ${cot.moeda_origem}`} onFechar={() => setCot(null)}>
        <div className="form">
          <label>Data<input type="date" value={cot.data} onChange={e => setCot({ ...cot, data: e.target.value })} /></label>
          <label>Destino<input value={cot.moeda_destino} maxLength={3} onChange={e => setCot({ ...cot, moeda_destino: e.target.value.toUpperCase() })} /></label>
          <label>Tipo<select value={cot.tipo} onChange={e => setCot({ ...cot, tipo: e.target.value })}>{['PTAX', 'COMPRA', 'VENDA', 'MEDIA', 'FISCAL'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Valor<input type="number" step="0.000001" value={cot.valor} onChange={e => setCot({ ...cot, valor: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/corporativo/cotacoes', { body: { ...cot, valor: Number(cot.valor) } }), setErro, () => { setCot(null); carregar(); carregarCot() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Calendário corporativo (ERP-0009) ------------------------------------------------------

export function Calendario() {
  const filiais = useLista('/filiais')
  const [filial, setFilial] = useState<number | null>(null)
  const [ano, setAno] = useState(new Date().getFullYear())
  const [cal, setCal] = useState<any | null>(null)
  const [exp, setExp] = useState<any | null>(null)
  const [nova, setNova] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { if (!filial && filiais.length) setFilial(filiais[0].id) }, [filiais, filial])
  const carregar = useCallback(() => {
    if (!filial) return
    api(`/corporativo/calendario?ano=${ano}&filial_id=${filial}`).then(setCal).catch(e => setErro(e.message))
    api(`/corporativo/calendario/expediente/${filial}`).then(setExp).catch(() => undefined)
  }, [ano, filial])
  useEffect(carregar, [carregar])
  const f = filiais.find(x => x.id === filial)
  const salvarExp = (campo: string, v: boolean) => tentar(() => api(`/corporativo/calendario/expediente/${filial}`, { method: 'PUT', body: { ...exp, [campo]: v } }), setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Calendário corporativo</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <select value={filial ?? ''} onChange={e => setFilial(Number(e.target.value))}>{filiais.map(x => <option key={x.id} value={x.id}>{x.codigo} {x.nome_fantasia || x.razao_social}</option>)}</select>
          <input type="number" value={ano} onChange={e => setAno(Number(e.target.value))} style={{ width: 90 }} />
          <button className="primario" onClick={() => setNova({ data: `${ano}-01-01`, descricao: '', natureza: 'FERIADO', abrangencia: 'MUNICIPAL', uf: f?.uf ?? '', codigo_ibge: f?.codigo_ibge ?? '', filial_id: filial, recorrente: true, bancario: false, compensacao: '' })}>Nova data</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Une os feriados nacionais calculados, os do RH (Folha → Feriados) e as datas cadastradas aqui por abrangência. Exceção bancária fecha só os bancos:
        vale para pagamentos e cobrança, não para o expediente. Os pagamentos recorrentes do Financeiro usam este calendário.</p>
      {exp && <div className="filtros">
        <label className="check"><input type="checkbox" checked={exp.sabado_util} onChange={e => salvarExp('sabado_util', e.target.checked)} /> Sábado é dia útil</label>
        <label className="check"><input type="checkbox" checked={exp.domingo_util} onChange={e => salvarExp('domingo_util', e.target.checked)} /> Domingo é dia útil</label>
        <label className="check"><input type="checkbox" checked={exp.ponto_facultativo_util} onChange={e => salvarExp('ponto_facultativo_util', e.target.checked)} /> Trabalha nos pontos facultativos</label>
      </div>}
      {cal && <>
        <div className="tabela"><table>
          <thead><tr><th></th>{MESES.map(m => <th key={m} className="num">{m}</th>)}<th className="num">Ano</th></tr></thead>
          <tbody>
            <tr><td>Dias úteis</td>{cal.meses.map((m: any) => <td key={m.mes} className="num">{m.dias_uteis}</td>)}<td className="num">{cal.dias_uteis_ano}</td></tr>
            <tr><td>Dias úteis bancários</td>{cal.meses.map((m: any) => <td key={m.mes} className="num">{m.dias_uteis_bancarios}</td>)}<td className="num">{cal.meses.reduce((s: number, m: any) => s + m.dias_uteis_bancarios, 0)}</td></tr>
          </tbody>
        </table></div>
        <div className="tabela" style={{ marginTop: 12 }}><table>
          <thead><tr><th>Data</th><th>Descrição</th><th>Natureza</th><th>Abrangência</th><th>Origem</th><th></th></tr></thead>
          <tbody>{cal.datas.map((d: any, i: number) => (
            <tr key={i}><td>{dataBR(d.data)}</td><td>{d.descricao}{d.compensacao && <div className="muted">{d.compensacao}</div>}</td>
              <td>{d.natureza}{d.bancario && ' (bancário)'}</td><td>{d.abrangencia}</td><td>{d.origem}</td>
              <td className="acoes">{d.origem === 'CADASTRO' && <button className="pequeno" onClick={() => tentar(() => api(`/corporativo/calendario/datas/${d.id}`, { method: 'DELETE' }), setErro, carregar)}>Excluir</button>}</td></tr>
          ))}</tbody>
        </table></div>
      </>}

      {nova && <Modal titulo="Nova data especial" onFechar={() => setNova(null)}>
        <div className="form">
          <label>Data<input type="date" value={nova.data} onChange={e => setNova({ ...nova, data: e.target.value })} /></label>
          <label className="span3">Descrição<input value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
          <label>Natureza<select value={nova.natureza} onChange={e => setNova({ ...nova, natureza: e.target.value })}><option>FERIADO</option><option>PONTO_FACULTATIVO</option><option>EXPEDIENTE_EXTRA</option></select></label>
          <label>Abrangência<select value={nova.abrangencia} onChange={e => setNova({ ...nova, abrangencia: e.target.value })}><option>NACIONAL</option><option>ESTADUAL</option><option>MUNICIPAL</option><option>FILIAL</option></select></label>
          {nova.abrangencia === 'ESTADUAL' && <label>UF<input value={nova.uf} maxLength={2} onChange={e => setNova({ ...nova, uf: e.target.value.toUpperCase() })} /></label>}
          {nova.abrangencia === 'MUNICIPAL' && <label>Código IBGE<input value={nova.codigo_ibge} onChange={e => setNova({ ...nova, codigo_ibge: e.target.value })} /></label>}
          <label className="check"><input type="checkbox" checked={nova.recorrente} onChange={e => setNova({ ...nova, recorrente: e.target.checked })} /> Repete todo ano</label>
          <label className="check"><input type="checkbox" checked={nova.bancario} onChange={e => setNova({ ...nova, bancario: e.target.checked })} /> Só bancos fecham</label>
          <label className="span4">Compensação<input value={nova.compensacao} onChange={e => setNova({ ...nova, compensacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/corporativo/calendario/datas', { body: {
          ...nova, uf: nova.abrangencia === 'ESTADUAL' ? nova.uf : null, codigo_ibge: nova.abrangencia === 'MUNICIPAL' ? nova.codigo_ibge : null,
          filial_id: nova.abrangencia === 'FILIAL' ? nova.filial_id : null, compensacao: nova.compensacao || null } }), setErro, () => { setNova(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Central de sequências (ERP-0010) ------------------------------------------------------

export function Sequencias() {
  const [lista, setLista] = useState<any[]>([])
  const [acao, setAcao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/corporativo/sequencias').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const enc = encodeURIComponent
  const confirmar = () => {
    const base = `/corporativo/sequencias/${enc(acao.escopo)}`
    const req = acao.tipo === 'config' ? api(`${base}/config`, { method: 'PUT', body: { descricao: acao.descricao || null, prefixo: acao.prefixo, sufixo: acao.sufixo, tamanho: Number(acao.tamanho), reinicio: acao.reinicio } })
      : acao.tipo === 'avancar' ? api(`${base}/avancar`, { body: { novo_ultimo: Number(acao.novo_ultimo), motivo: acao.motivo } })
        : api(`${base}/reservas`, { body: { inicio: Number(acao.inicio), fim: Number(acao.fim), motivo: acao.motivo, expira_em: acao.expira_em || null } })
    return tentar(() => req, setErro, () => { setAcao(null); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Central de sequências</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Toda numeração automática do ERP (movimentos, NF-e, lançamentos, compras) com reserva de linha no banco — dois usuários nunca recebem o mesmo
        número. A sequência só avança; a faixa reservada é saltada pela numeração automática enquanto vigente.</p>
      <div className="tabela"><table>
        <thead><tr><th>Documento</th><th>Empresa / filial</th><th className="num">Último</th><th className="num">Próximo</th><th>Reservas</th><th></th></tr></thead>
        <tbody>{lista.map(s => (
          <tr key={s.escopo}><td>{s.descricao || s.documento}<div className="muted">{s.escopo}</div></td><td>{s.filial ?? s.empresa}</td>
            <td className="num">{s.ultimo}</td><td className="num">{s.proximo_formatado}</td>
            <td>{s.reservas.map((r: any) => <div key={r.id}>{r.inicio}–{r.fim}: {r.motivo}{r.expira_em && ` (até ${dataBR(r.expira_em)})`} <button className="pequeno" onClick={() => tentar(() => api(`/corporativo/sequencias/reservas/${r.id}`, { method: 'DELETE' }), setErro, carregar)}>Cancelar</button></div>)}</td>
            <td className="acoes">
              {!s.periodo && <button className="pequeno" onClick={() => setAcao({ tipo: 'config', escopo: s.escopo, descricao: s.descricao ?? '', prefixo: s.prefixo, sufixo: s.sufixo, tamanho: s.tamanho, reinicio: s.reinicio ?? 'NUNCA' })}>Formato</button>}
              <button className="pequeno" onClick={() => setAcao({ tipo: 'reserva', escopo: s.escopo, inicio: s.proximo, fim: s.proximo + 99, motivo: '', expira_em: '' })}>Reservar faixa</button>
              <button className="pequeno" onClick={() => setAcao({ tipo: 'avancar', escopo: s.escopo, novo_ultimo: s.ultimo + 1, motivo: '' })}>Avançar</button></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma sequência usada ainda.</div>}</div>

      {acao && <Modal titulo={{ config: 'Formato de exibição', avancar: 'Avançar numeração', reserva: 'Reservar faixa' }[acao.tipo as string] + ` — ${acao.escopo}`} onFechar={() => setAcao(null)}>
        <div className="form">
          {acao.tipo === 'config' && <>
            <label className="span4">Descrição<input value={acao.descricao} onChange={e => setAcao({ ...acao, descricao: e.target.value })} /></label>
            <label>Prefixo<input value={acao.prefixo} onChange={e => setAcao({ ...acao, prefixo: e.target.value })} /></label>
            <label>Sufixo<input value={acao.sufixo} onChange={e => setAcao({ ...acao, sufixo: e.target.value })} /></label>
            <label>Tamanho (zeros à esquerda)<input type="number" min={0} max={15} value={acao.tamanho} onChange={e => setAcao({ ...acao, tamanho: e.target.value })} /></label>
            <label>Reinício da numeração<select value={acao.reinicio} onChange={e => setAcao({ ...acao, reinicio: e.target.value })}>
              <option value="NUNCA">Nunca (contínua)</option><option value="ANUAL">A cada exercício (ano)</option><option value="MENSAL">A cada mês</option></select></label></>}
          {acao.tipo === 'avancar' && <label>Novo último número<input type="number" value={acao.novo_ultimo} onChange={e => setAcao({ ...acao, novo_ultimo: e.target.value })} /></label>}
          {acao.tipo === 'reserva' && <>
            <label>Número inicial<input type="number" value={acao.inicio} onChange={e => setAcao({ ...acao, inicio: e.target.value })} /></label>
            <label>Número final<input type="number" value={acao.fim} onChange={e => setAcao({ ...acao, fim: e.target.value })} /></label>
            <label>Expira em<input type="date" value={acao.expira_em} onChange={e => setAcao({ ...acao, expira_em: e.target.value })} /></label></>}
          {acao.tipo !== 'config' && <label className="span4">Motivo<input value={acao.motivo} onChange={e => setAcao({ ...acao, motivo: e.target.value })} /></label>}
        </div>
        <div className="botoes"><button className="primario" onClick={confirmar}>Confirmar</button></div>
      </Modal>}
    </>
  )
}

// ---- Políticas corporativas (ERP-0011) -------------------------------------------------------

async function baixarAnexo(id: number, revisao: number, nome: string) {
  const r = await fetch(`/api/corporativo/politicas/${id}/versoes/${revisao}/anexo`, { headers: { Authorization: `Bearer ${getToken()}` } })
  const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = nome; a.click()
}

export function Politicas() {
  const usuarios = useLista('/usuarios')
  const unidades = useLista('/corporativo/unidades')
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [sel, setSel] = useState<any | null>(null)
  const [versao, setVersao] = useState<any | null>(null)
  const [decisao, setDecisao] = useState<any | null>(null)
  const [cien, setCien] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/corporativo/politicas').then(l => { setLista(l); setSel((s: any) => s && l.find(x => x.id === s.id)) }).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  useEffect(() => { if (sel) api(`/corporativo/politicas/${sel.id}/ciencias`).then(setCien).catch(() => undefined) }, [sel])
  const nomeUsuario = (id: number | null) => usuarios.find(u => u.id === id)?.nome ?? '—'
  const anexar = (revisao: number, arquivo: File) => tentar(() => { const f = new FormData(); f.append('arquivo', arquivo); return api(`/corporativo/politicas/${sel.id}/versoes/${revisao}/anexo`, { form: f }) }, setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Políticas corporativas</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ codigo: '', tipo: 'COMPRAS', titulo: '', vigencia_inicial: '', vigencia_final: '', unidades: [], excecoes_permitidas: '', aprovador_id: null, exige_ciencia: true })}>Nova política</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Cada revisão é redigida, enviada e aprovada por outra pessoa (o aprovador designado, quando houver). A revisão aprovada substitui a anterior e
        pede nova ciência de todos os usuários.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Política</th><th>Tipo</th><th>Revisão vigente</th><th>Aprovador</th><th>Vigência</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(p => (
          <tr key={p.id} className={sel?.id === p.id ? 'selecionada' : ''} onClick={() => setSel(p)} style={{ cursor: 'pointer' }}>
            <td>{p.codigo}</td><td>{p.titulo}</td><td>{p.tipo}</td><td>{p.revisao_vigente ?? '—'}</td><td>{nomeUsuario(p.aprovador_id)}</td>
            <td>{p.vigencia_inicial ? dataBR(p.vigencia_inicial) : '—'}{p.vigencia_final && ` a ${dataBR(p.vigencia_final)}`}</td><td><Situacao s={p.estado} /></td>
            <td className="acoes" onClick={e => e.stopPropagation()}>
              {p.estado !== 'REVOGADA' && <button className="pequeno" onClick={() => setForm({ ...p, vigencia_inicial: p.vigencia_inicial ?? '', vigencia_final: p.vigencia_final ?? '', excecoes_permitidas: p.excecoes_permitidas ?? '' })}>Editar</button>}
              {p.estado === 'VIGENTE' && <button className="pequeno" onClick={() => tentar(() => api(`/corporativo/politicas/${p.id}/revogar`, { method: 'POST' }), setErro, carregar)}>Revogar</button>}</td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma política.</div>}</div>

      {sel && <>
        <div className="topo" style={{ marginTop: 16 }}><h2>Revisões de {sel.codigo}</h2>
          {sel.estado !== 'REVOGADA' && <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setVersao({ alteracao: '', texto: sel.versoes.at(-1)?.texto ?? '' })}>Nova revisão</button></div>}</div>
        <div className="tabela"><table>
          <thead><tr><th>Rev.</th><th>Alteração</th><th>Autor</th><th>Aprovador</th><th>Data</th><th>Situação</th><th></th></tr></thead>
          <tbody>{sel.versoes.map((v: any) => (
            <tr key={v.id}><td>{v.revisao}</td><td>{v.alteracao}{v.parecer && <div className="muted">Parecer: {v.parecer}</div>}</td><td>{nomeUsuario(v.autor_id)}</td><td>{nomeUsuario(v.aprovador_id)}</td>
              <td>{dataBR(v.aprovada_em ?? v.criada_em)}</td><td><Situacao s={v.estado} /></td>
              <td className="acoes">
                {v.tem_anexo && <button className="pequeno" onClick={() => baixarAnexo(sel.id, v.revisao, v.anexo_nome)}>Anexo</button>}
                {['RASCUNHO', 'REPROVADA'].includes(v.estado) && <>
                  <label className="botao pequeno">Anexar<input type="file" hidden onChange={e => e.target.files?.[0] && anexar(v.revisao, e.target.files[0])} /></label>
                  <button className="pequeno" onClick={() => tentar(() => api(`/corporativo/politicas/${sel.id}/versoes/${v.revisao}/enviar`, { method: 'POST' }), setErro, carregar)}>Enviar</button></>}
                {v.estado === 'EM_APROVACAO' && <button className="pequeno primario" onClick={async () => { const r = await api<any>(`/corporativo/politicas/${sel.id}/simular`).catch(() => ({ conflitos: [] })); setDecisao({ revisao: v.revisao, aprovar: true, parecer: '', conflitos: r.conflitos }) }}>Decidir</button>}
              </td></tr>
          ))}</tbody>
        </table>{sel.versoes.length === 0 && <div className="vazio">Nenhuma revisão.</div>}</div>
        {cien && cien.revisao && <p className="muted">Revisão {cien.revisao}: {cien.deram_ciencia.length} ciência(s), {cien.pendentes.length} pendente(s)
          {cien.pendentes.length > 0 && ` — ${cien.pendentes.slice(0, 10).map((u: any) => u.nome).join(', ')}${cien.pendentes.length > 10 ? '…' : ''}`}.</p>}
      </>}

      {form && <Modal titulo={form.id ? `Política ${form.codigo}` : 'Nova política'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Código<input value={form.codigo} disabled={!!form.id} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{['COMPRAS', 'ALCADAS', 'VIAGENS', 'TI', 'COMPLIANCE', 'LGPD', 'RH', 'FINANCEIRA'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span2">Título<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
          <label>Vigência inicial<input type="date" value={form.vigencia_inicial} onChange={e => setForm({ ...form, vigencia_inicial: e.target.value })} /></label>
          <label>Vigência final<input type="date" value={form.vigencia_final} onChange={e => setForm({ ...form, vigencia_final: e.target.value })} /></label>
          <label>Aprovador<select value={form.aprovador_id ?? ''} onChange={e => setForm({ ...form, aprovador_id: e.target.value ? Number(e.target.value) : null })}><option value="">Qualquer com permissão</option>{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
          <label className="check"><input type="checkbox" checked={form.exige_ciencia} onChange={e => setForm({ ...form, exige_ciencia: e.target.checked })} /> Exige ciência</label>
          <label className="span2">Unidades vinculadas<select multiple size={4} value={form.unidades.map(String)} onChange={e => setForm({ ...form, unidades: [...e.target.selectedOptions].map(o => Number(o.value)) })}>
            {unidades.map(u => <option key={u.id} value={u.id}>{u.codigo} {u.nome}</option>)}</select></label>
          <label className="span2">Exceções permitidas<textarea value={form.excecoes_permitidas} onChange={e => setForm({ ...form, excecoes_permitidas: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `/corporativo/politicas/${form.id}` : '/corporativo/politicas', { method: form.id ? 'PUT' : 'POST', body: {
          codigo: form.codigo, tipo: form.tipo, titulo: form.titulo, vigencia_inicial: form.vigencia_inicial || null, vigencia_final: form.vigencia_final || null,
          unidades: form.unidades, excecoes_permitidas: form.excecoes_permitidas || null, aprovador_id: form.aprovador_id, exige_ciencia: form.exige_ciencia } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}

      {versao && <Modal titulo={`Nova revisão de ${sel.codigo}`} onFechar={() => setVersao(null)} largo>
        <div className="form">
          <label className="span4">O que mudou<input value={versao.alteracao} onChange={e => setVersao({ ...versao, alteracao: e.target.value })} /></label>
          <label className="span4">Texto da política<textarea rows={12} value={versao.texto} onChange={e => setVersao({ ...versao, texto: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/corporativo/politicas/${sel.id}/versoes`, { body: versao }), setErro, () => { setVersao(null); carregar() })}>Criar revisão</button></div>
      </Modal>}

      {decisao && <Modal titulo={`Decidir revisão ${decisao.revisao}`} onFechar={() => setDecisao(null)}>
        {decisao.conflitos?.length > 0 && <div className="erro">Conflito de vigência (mesmo tipo e unidade): {decisao.conflitos.map((c: any) => `${c.codigo} (${c.vigencia_inicial ? dataBR(c.vigencia_inicial) : 'sem início'} a ${c.vigencia_final ? dataBR(c.vigencia_final) : 'sem fim'})`).join(', ')}. A aprovação será recusada até ajustar.</div>}
        <div className="form">
          <label>Decisão<select value={decisao.aprovar ? 's' : 'n'} onChange={e => setDecisao({ ...decisao, aprovar: e.target.value === 's' })}><option value="s">Aprovar</option><option value="n">Reprovar</option></select></label>
          <label className="span4">Parecer<textarea value={decisao.parecer} onChange={e => setDecisao({ ...decisao, parecer: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/corporativo/politicas/${sel.id}/versoes/${decisao.revisao}/decidir`, { body: { aprovar: decisao.aprovar, parecer: decisao.parecer || null } }), setErro, () => { setDecisao(null); carregar() })}>Confirmar</button></div>
      </Modal>}
    </>
  )
}

export function MinhasPoliticas() {
  const [lista, setLista] = useState<any[]>([])
  const [aberta, setAberta] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/corporativo/minhas-politicas').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Políticas da empresa</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {lista.some(p => p.pendente) && <div className="aviso">Há {lista.filter(p => p.pendente).length} política(s) aguardando sua ciência.</div>}
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Política</th><th>Tipo</th><th>Revisão</th><th>Aprovada em</th><th>Ciência</th><th></th></tr></thead>
        <tbody>{lista.map(p => (
          <tr key={p.id}><td>{p.codigo}</td><td>{p.titulo}</td><td>{p.tipo}</td><td>{p.revisao}</td><td>{dataBR(p.aprovada_em)}</td>
            <td>{p.pendente ? <span className="status ABERTO">PENDENTE</span> : <span className="status FATURADO">REGISTRADA</span>}</td>
            <td className="acoes"><button className="pequeno" onClick={() => { setAberta(p); if (p.pendente) api(`/corporativo/politicas/${p.id}/visualizar`, { method: 'POST' }).catch(() => undefined) /* V10 F25: leitura registrada antes da ciência */ }}>Ler</button></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma política vigente.</div>}</div>
      {aberta && <Modal titulo={`${aberta.codigo} — ${aberta.titulo} (rev. ${aberta.revisao})`} onFechar={() => setAberta(null)} largo>
        <div style={{ whiteSpace: 'pre-wrap', maxHeight: '55vh', overflow: 'auto' }}>{aberta.texto}</div>
        <div className="botoes">
          {aberta.tem_anexo && <button onClick={() => baixarAnexo(aberta.id, aberta.revisao, `${aberta.codigo}-rev${aberta.revisao}`)}>Baixar anexo</button>}
          {aberta.pendente && <button className="primario" onClick={() => tentar(() => api(`/corporativo/politicas/${aberta.id}/ciencia`, { method: 'POST' }), setErro, () => { setAberta(null); carregar() })}>Li e estou ciente</button>}
        </div>
      </Modal>}
    </>
  )
}

// ---- Organograma e hierarquia de chefias (ERP-0005) -----------------------------------------

const TIPOS_NO = ['PRESIDENCIA', 'DIRETORIA', 'GERENCIA', 'COORDENACAO', 'SETOR', 'EQUIPE']

function NoArvore({ n, nivel, editar, cadeia }: { n: any; nivel: number; editar: (n: any) => void; cadeia: (n: any) => void }) {
  return <>
    <tr className={n.ativo ? '' : 'muted'}><td style={{ paddingLeft: 8 + nivel * 22 }}>{nivel > 0 && '└ '}<b>{n.nome}</b> <span className="muted">{n.codigo} · {n.tipo.toLowerCase()}</span></td>
      <td>{n.chefe ?? <span className="status CANCELADO">sem chefe</span>}{n.substituto && <div className="muted">substituto: {n.substituto}</div>}</td>
      <td className="num">{n.pessoas}</td><td className="num">{n.pessoas_total}</td>
      <td><button className="pequeno" onClick={() => editar(n)}>Editar</button><button className="pequeno" onClick={() => cadeia(n)}>Cadeia de chefia</button></td></tr>
    {n.filhos.map((f: any) => <NoArvore key={f.id} n={f} nivel={nivel + 1} editar={editar} cadeia={cadeia} />)}
  </>
}

export function Organograma() {
  const usuarios = useLista('/usuarios')
  const departamentos = useLista('/folha/departamentos')
  const centros = useLista('/contabil/centros-custo')
  const [arvore, setArvore] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [cadeia, setCadeia] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/corporativo/organograma').then(setArvore).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const todos: any[] = []
  const achatar = (ns: any[]) => ns.forEach(n => { todos.push(n); achatar(n.filhos) })
  achatar(arvore)
  const salvar = () => tentar(() => {
    const body = { ...form, pai_id: Number(form.pai_id) || null, chefe_id: Number(form.chefe_id) || null, substituto_id: Number(form.substituto_id) || null,
      departamento_id: Number(form.departamento_id) || null, centro_custo_id: Number(form.centro_custo_id) || null, ordem: Number(form.ordem) || 0 }
    return form.id ? api(`/corporativo/organograma/${form.id}`, { method: 'PUT', body }) : api('/corporativo/organograma', { body })
  }, setErro, () => { setForm(null); carregar() })
  const sel = (campo: string, lista: any[], rotulo: (x: any) => string) =>
    <select value={form[campo] ?? ''} onChange={e => setForm({ ...form, [campo]: e.target.value })}><option value="">—</option>{lista.map(x => <option key={x.id} value={x.id}>{rotulo(x)}</option>)}</select>
  return (
    <>
      <div className="topo"><h1>Organograma</h1><button className="primario" onClick={() => setForm({ codigo: '', nome: '', tipo: todos.length ? 'SETOR' : 'PRESIDENCIA', pai_id: todos[0]?.id ?? '', chefe_id: '', substituto_id: '', departamento_id: '', centro_custo_id: '', ordem: 0, ativo: true })}>Nova área</button></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Áreas da empresa com chefe e substituto. O quadro de pessoas vem do departamento da folha; a cadeia de chefia sobe até o topo e, quando a
        área está sem chefe, o substituto (ou o nível de cima) responde.</p>
      <div className="tabela"><table><thead><tr><th>Área</th><th>Chefe</th><th className="num">Pessoas</th><th className="num">Com subordinadas</th><th /></tr></thead>
        <tbody>{arvore.map(n => <NoArvore key={n.id} n={n} nivel={0} editar={x => setForm({ ...x, pai_id: x.pai_id ?? '', chefe_id: x.chefe_id ?? '', substituto_id: x.substituto_id ?? '', departamento_id: x.departamento_id ?? '', centro_custo_id: x.centro_custo_id ?? '' })}
          cadeia={x => tentar(async () => setCadeia({ area: x.nome, niveis: await api(`/corporativo/organograma/${x.id}/cadeia`) }), setErro)} />)}</tbody></table>
        {arvore.length === 0 && <div className="vazio">Comece pela área do topo (presidência ou diretoria geral).</div>}</div>
      {form && <Modal titulo={form.id ? `Área ${form.nome}` : 'Nova área'} onFechar={() => setForm(null)}><div className="form">
        <label>Código<input value={form.codigo} disabled={!!form.id} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{TIPOS_NO.map(t => <option key={t}>{t}</option>)}</select></label>
        <label className="span2">Área superior{sel('pai_id', todos.filter(x => x.id !== form.id), x => `${x.codigo} ${x.nome}`)}</label>
        <label>Chefe{sel('chefe_id', usuarios, x => x.nome)}</label>
        <label>Substituto{sel('substituto_id', usuarios, x => x.nome)}</label>
        <label className="span2">Departamento (folha){sel('departamento_id', departamentos, x => `${x.codigo} ${x.descricao}`)}</label>
        <label className="span2">Centro de custo{sel('centro_custo_id', centros, x => `${x.codigo} ${x.descricao}`)}</label>
        <label>Ordem<input type="number" value={form.ordem} onChange={e => setForm({ ...form, ordem: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativa</label>
        <div className="botoes span4"><button className="primario" onClick={salvar}>Salvar</button></div></div></Modal>}
      {cadeia && <Modal titulo={`Cadeia de chefia — ${cadeia.area}`} onFechar={() => setCadeia(null)} estreito>
        <ol>{cadeia.niveis.map((n: any) => <li key={n.no_id}><b>{n.area}</b> ({n.tipo.toLowerCase()}): {n.responsavel ?? <span className="status CANCELADO">vago</span>}{n.e_substituto && ' (substituto)'}</li>)}</ol></Modal>}
    </>
  )
}
