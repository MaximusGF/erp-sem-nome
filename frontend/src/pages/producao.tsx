// Produção e MRP (claude-2) — Atlas ERP-0244 a ERP-0257
import { useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Abas, Eventos, Grade, Sel, Situacao, n, pedirMotivo, tentar, useCad, useLista } from './estoque_wms'
import { confirmar, pedirTexto } from '../components/Dialogo'

const qs = (f: Record<string, string>) => new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString()
const agora = (h = 0) => { const d = new Date(Date.now() + h * 3600000); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16) }
const dh = (s?: string | null) => (s ? `${dataBR(s)} ${String(s).slice(11, 16)}` : '')
const STATUS_OP = ['PLANEJADA', 'FIRME', 'LIBERADA', 'EM_PROCESSO', 'CONCLUIDA', 'ENCERRADA', 'CANCELADA']
const NATUREZAS = ['ENERGIA', 'TERCEIROS', 'DEPRECIACAO', 'MANUTENCAO', 'OUTROS']
const MOTIVOS_PARADA = ['SETUP', 'MANUTENCAO', 'QUEBRA', 'FALTA_MATERIAL', 'FALTA_OPERADOR', 'QUALIDADE', 'ENERGIA', 'OUTROS']

function Opcoes({ valor, onChange, opcoes }: { valor: string; onChange: (v: string) => void; opcoes: string[] }) {
  return <select value={valor} onChange={e => onChange(e.target.value)}>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select>
}

function Lista({ rotulo, valor, onChange, opcoes, vazio = 'Todas' }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: string[]; vazio?: string }) {
  return <label>{rotulo}<select value={valor} onChange={e => onChange(e.target.value)}><option value="">{vazio}</option>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select></label>
}

function useApoio() {
  const [centros, setCentros] = useState<any[]>([])
  const [ordens, setOrdens] = useState<any[]>([])
  const carregarOrdens = () => api('/producao/ordens').then(setOrdens).catch(() => undefined)
  useEffect(() => { api('/producao/centros').then(setCentros).catch(() => undefined); carregarOrdens() }, [])
  return { centros, ordens, carregarOrdens, rotCentro: (c: any) => `${c.codigo} - ${c.descricao}`, rotOrdem: (o: any) => `OP ${o.numero} · ${o.produto} · ${o.status.replace(/_/g, ' ')}` }
}

function useOrdem(id: string) {
  const [op, setOp] = useState<any>(null)
  useEffect(() => { if (id) api(`/producao/ordens/${id}`).then(setOp).catch(() => setOp(null)); else setOp(null) }, [id])
  return op
}

// ---- ERP-0244 Painel ----------------------------------------------------------------------------------

export function PainelProducao() {
  const [periodo, setPeriodo] = useState({ inicio: hoje().slice(0, 8) + '01', fim: hoje() })
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/producao/painel?${qs(periodo)}`).then(r => { setD(r); setErro('') }).catch(e => setErro(e.message)) }, [periodo])
  const kpi = (r: string, v: any, alerta = false) => <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{v}</div></div>
  return (
    <>
      <div className="topo"><h1>Painel da produção</h1></div>
      <div className="filtros"><label>De<input type="date" value={periodo.inicio} onChange={e => setPeriodo({ ...periodo, inicio: e.target.value })} /></label>
        <label>Até<input type="date" value={periodo.fim} onChange={e => setPeriodo({ ...periodo, fim: e.target.value })} /></label></div>
      {erro && <div className="erro">{erro}</div>}
      {d && <>
        <div className="cards">
          {kpi('Ordens abertas', d.ordens_abertas)}{kpi('Ordens atrasadas', d.atrasos, d.atrasos > 0)}
          {kpi('Quantidade boa apontada', num(d.quantidade_boa, 2))}{kpi('Sucata (refugo)', `${num(d.sucata, 2)} (${num(d.sucata_percentual, 1)}%)`, d.sucata_percentual > 5)}
          {kpi('Eficiência', d.eficiencia === null ? '—' : `${num(d.eficiencia, 1)}%`)}{kpi('Horas apontadas', num(d.horas_apontadas, 1))}
          {kpi('Paradas', `${d.paradas} (${d.paradas_minutos} min)`, d.paradas_minutos > 0)}{kpi('Custo das paradas', brl(d.custo_paradas))}
          {kpi('Produzido no período', num(d.producao_quantidade, 2))}{kpi('Custo industrial (entradas)', brl(d.custo_industrial))}
        </div>
        <h2>Ordens por situação</h2>
        <div className="cards">{STATUS_OP.map(s => <div key={s} className="card kpi"><div className="rotulo">{s.replace(/_/g, ' ')}</div><div className="valor">{d.ordens_por_status[s] ?? 0}</div></div>)}</div>
        <h2>Centros de trabalho</h2>
        <div className="tabela"><table><thead><tr><th>Centro</th><th className="num">Capacidade (h)</th><th className="num">Carga pendente (h)</th><th className="num">Capacidade usada</th><th className="num">Horas paradas</th><th className="num">Disponibilidade</th></tr></thead>
          <tbody>{d.centros.map((c: any) => <tr key={c.centro_trabalho_id} className={c.capacidade_usada > 100 ? 'alerta' : ''}><td>{c.centro_trabalho}</td><td className="num">{num(c.capacidade, 1)}</td><td className="num">{num(c.carga, 1)}</td><td className="num">{c.capacidade_usada === null ? '—' : `${num(c.capacidade_usada, 1)}%`}</td><td className="num">{num(c.horas_paradas, 1)}</td><td className="num">{c.disponibilidade === null ? '—' : `${num(c.disponibilidade, 1)}%`}</td></tr>)}</tbody></table>
          {d.centros.length === 0 && <div className="vazio">Nenhum centro de trabalho.</div>}</div>
        {d.ordens_atrasadas.length > 0 && <><h2>Ordens atrasadas</h2><div className="tabela"><table><thead><tr><th>OP</th><th>Fim previsto</th><th>Situação</th></tr></thead>
          <tbody>{d.ordens_atrasadas.map((o: any) => <tr key={o.id}><td>{o.numero}</td><td>{dataBR(o.data_fim_prevista)}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table></div></>}
        {Object.keys(d.paradas_por_motivo).length > 0 && <><h2>Paradas por motivo (min)</h2>
          <div className="cards">{Object.entries(d.paradas_por_motivo).map(([k, v]) => <div key={k} className="card kpi"><div className="rotulo">{k.replace(/_/g, ' ')}</div><div className="valor">{String(v)}</div></div>)}</div></>}
      </>}
    </>
  )
}

// ---- Centros de trabalho e parâmetros ------------------------------------------------------------------

export function CentrosTrabalho() {
  const { pode } = useAuth()
  const { lista, carregar, erro, setErro } = useLista('/producao/centros')
  const [form, setForm] = useState<any>(null)
  const [centros, setCentros] = useState<any[]>([])
  useEffect(() => { api('/contabil/centros-custo').then(setCentros).catch(() => undefined) }, [])
  const salvar = () => tentar(() => api(form.id ? `/producao/centros/${form.id}` : '/producao/centros', { method: form.id ? 'PUT' : 'POST', body: {
    ...form, horas_dia: Number(form.horas_dia), recursos: Number(form.recursos), eficiencia: Number(form.eficiencia), custo_hora: Number(form.custo_hora), custo_indireto_hora: Number(form.custo_indireto_hora),
    planta: form.planta || null, centro_custo_id: n(form.centro_custo_id) } }), setErro, () => { setForm(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Centros de trabalho</h1>{pode('PRD_CENTROS', 'incluir') && <button className="primario" onClick={() => setForm({ codigo: '', descricao: '', planta: '', horas_dia: 8, recursos: 1, eficiencia: 100, dias_semana: '12345', custo_hora: 0, custo_indireto_hora: 0, centro_custo_id: '', ativo: true })}>Novo centro</button>}</div>
      <p className="muted">Capacidade diária = horas/dia × recursos × eficiência, nos dias da semana informados (1 = segunda … 7 = domingo). Custo/hora de mão de obra e de indiretos alimenta o custo padrão, o apontamento e o custo das paradas.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th>Planta</th><th className="num">Horas/dia</th><th className="num">Recursos</th><th className="num">Eficiência</th><th>Dias</th><th className="num">Capacidade/dia</th><th className="num">MO/h</th><th className="num">CIF/h</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className="clicavel" onClick={() => pode('PRD_CENTROS', 'alterar') && setForm({ ...c, planta: c.planta ?? '', centro_custo_id: c.centro_custo_id ?? '' })}><td>{c.codigo}</td><td>{c.descricao}</td><td>{c.planta}</td><td className="num">{num(c.horas_dia, 1)}</td><td className="num">{c.recursos}</td><td className="num">{num(c.eficiencia, 0)}%</td><td>{c.dias_semana}</td><td className="num">{num(c.capacidade_diaria, 1)}</td><td className="num">{brl(c.custo_hora)}</td><td className="num">{brl(c.custo_indireto_hora)}</td><td>{c.ativo ? 'ativo' : 'inativo'}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum centro de trabalho.</div>}</div>
      {form && <Modal titulo={form.id ? `Centro ${form.codigo}` : 'Novo centro de trabalho'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label>Código *<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span2">Descrição *<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Planta<input value={form.planta} onChange={e => setForm({ ...form, planta: e.target.value })} /></label>
          <label>Horas por dia<input type="number" step="0.5" value={form.horas_dia} onChange={e => setForm({ ...form, horas_dia: e.target.value })} /></label>
          <label>Recursos<input type="number" min={1} value={form.recursos} onChange={e => setForm({ ...form, recursos: e.target.value })} /></label>
          <label>Eficiência (%)<input type="number" value={form.eficiencia} onChange={e => setForm({ ...form, eficiencia: e.target.value })} /></label>
          <label>Dias da semana<input value={form.dias_semana} onChange={e => setForm({ ...form, dias_semana: e.target.value })} /></label>
          <label>Custo MO/hora<input type="number" step="0.01" value={form.custo_hora} onChange={e => setForm({ ...form, custo_hora: e.target.value })} /></label>
          <label>Custo indireto/hora<input type="number" step="0.01" value={form.custo_indireto_hora} onChange={e => setForm({ ...form, custo_indireto_hora: e.target.value })} /></label>
          <label className="span2">Centro de custo<Sel itens={centros} value={form.centro_custo_id} rotulo={c => `${c.codigo} - ${c.descricao}`} onChange={v => setForm({ ...form, centro_custo_id: v })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativo</label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

export function ParametrosProducao() {
  const { pode } = useAuth()
  const cad = useCad()
  const [p, setP] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api('/producao/parametros').then(setP).catch(e => setErro(e.message)) }, [])
  const conta = (campo: string, rotulo: string) => <label className="span2">{rotulo}<Sel itens={cad.contas} value={p[campo]} rotulo={cad.rotConta} vazio="(não contabiliza)" onChange={v => setP({ ...p, [campo]: n(v) })} /></label>
  return (
    <>
      <div className="topo"><h1>Parâmetros da produção</h1></div>
      <p className="muted">Sem as contas, a produção movimenta o estoque mas não contabiliza. Consumo: D elaboração / C materiais; apontamento: D elaboração / C MO e CIF aplicados; entrada: D acabados / C elaboração pelo custo padrão; encerramento: a sobra da elaboração vai para a variação.</p>
      {erro && <div className="erro">{erro}</div>}
      {p && <div className="card"><div className="form">
        {conta('conta_materiais_id', 'Estoque de materiais')}{conta('conta_processo_id', 'Produção em elaboração')}{conta('conta_acabados_id', 'Estoque de acabados')}
        {conta('conta_mao_obra_id', 'Mão de obra aplicada')}{conta('conta_indiretos_id', 'Custos indiretos aplicados')}{conta('conta_variacao_id', 'Variação de produção')}
        <label>Tolerância de consumo (%)<input type="number" step="0.01" value={p.tolerancia_consumo} onChange={e => setP({ ...p, tolerancia_consumo: e.target.value })} /></label>
        <label>Tolerância de produção (%)<input type="number" step="0.01" value={p.tolerancia_producao} onChange={e => setP({ ...p, tolerancia_producao: e.target.value })} /></label>
      </div>{pode('PRD_PARAMETROS', 'alterar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/producao/parametros', { method: 'PUT', body: { ...p, tolerancia_consumo: Number(p.tolerancia_consumo), tolerancia_producao: Number(p.tolerancia_producao) } }), setErro, setP)}>Salvar</button></div>}</div>}
    </>
  )
}

// ---- ERP-0245 Ficha técnica e ERP-0246 Roteiro ------------------------------------------------------------

export function FichasTecnicas() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ produto_id: '', status: '' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/fichas?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/producao/fichas/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/producao/fichas/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/fichas/${form.id}` : '/producao/fichas', { method: form.id ? 'PUT' : 'POST', body: {
    produto_id: n(form.produto_id), validade_inicio: form.validade_inicio, validade_fim: form.validade_fim || null, quantidade_base: Number(form.quantidade_base), unidade: form.unidade || 'UN', rendimento_esperado: Number(form.rendimento_esperado),
    metodo_producao: form.metodo_producao, planta: form.planta || null, observacao: form.observacao || null,
    itens: form.itens.map((i: any) => ({ componente_id: n(i.componente_id), quantidade: Number(i.quantidade), unidade: i.unidade || 'UN', perda_percentual: Number(i.perda_percentual || 0), substituto_id: n(i.substituto_id) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Ficha técnica (BOM)</h1>{pode('PRD_FICHAS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ produto_id: '', validade_inicio: hoje(), validade_fim: '', quantidade_base: 1, unidade: 'UN', rendimento_esperado: 100, metodo_producao: 'DISCRETA', planta: '', observacao: '', itens: [{ componente_id: '', quantidade: '', unidade: 'UN', perda_percentual: 0, substituto_id: '' }] }) }}>Nova ficha</button>}</div>
      <div className="filtros"><label>Produto<Sel itens={cad.produtos} value={filtro.produto_id} vazio="Todos" rotulo={cad.rotProduto} onChange={v => setFiltro({ ...filtro, produto_id: v })} /></label>
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'ATIVA', 'OBSOLETA']} /></div>
      <p className="muted">Estrutura multinível por versão: só a rascunho se altera; ativar torna obsoleta a versão ativa anterior. Componente não pode usar o próprio acabado (estrutura circular). A explosão mostra a quantidade bruta de cada nível.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Produto</th><th>Versão</th><th>Validade</th><th className="num">Qtd base</th><th className="num">Rendimento</th><th>Método</th><th className="num">Componentes</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(f => <tr key={f.id} className={`clicavel${sel?.id === f.id ? ' selecionada' : ''}`} onClick={() => abrir(f.id)}><td>{f.produto}</td><td>v{f.versao}</td><td>{dataBR(f.validade_inicio)}{f.validade_fim && ` a ${dataBR(f.validade_fim)}`}</td><td className="num">{num(f.quantidade_base, 4)} {f.unidade}</td><td className="num">{num(f.rendimento_esperado, 1)}%</td><td>{f.metodo_producao}</td><td className="num">{f.itens.length}</td><td><Situacao s={f.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma ficha técnica.</div>}</div>
      {sel && <>
        <h2>{sel.produto} · v{sel.versao} · versões: {sel.versoes.map((v: any) => `v${v.versao} ${v.status.toLowerCase()}`).join(', ')}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PRD_FICHAS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, validade_fim: sel.validade_fim ?? '', planta: sel.planta ?? '', observacao: sel.observacao ?? '', itens: sel.itens.map((i: any) => ({ componente_id: i.componente_id, quantidade: i.quantidade, unidade: i.unidade, perda_percentual: i.perda_percentual, substituto_id: i.substituto_id ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRD_FICHAS', 'ativar') && <button className="primario" onClick={async () => (await confirmar('Ativar esta versão (a ativa anterior fica obsoleta)?')) && acao('ativar')}>Ativar</button>}
          {sel.status === 'ATIVA' && pode('PRD_FICHAS', 'incluir') && <button onClick={() => acao('nova-versao')}>Nova versão</button>}
          {sel.status === 'ATIVA' && pode('PRD_FICHAS', 'ativar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da obsolescência:'); if (m) acao('obsoletar', { motivo: m }) }}>Tornar obsoleta</button>}
          {sel.status === 'RASCUNHO' && pode('PRD_FICHAS', 'excluir') && <button className="perigo" onClick={async () => (await confirmar('Excluir a ficha?')) && tentar(() => api(`/producao/fichas/${sel.id}`, { method: 'DELETE' }), setErro, () => { setSel(null); carregar() })}>Excluir</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Componente</th><th className="num">Quantidade</th><th>Un</th><th className="num">Perda %</th><th>Substituto</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.componente}</td><td className="num">{num(i.quantidade, 6)}</td><td>{i.unidade}</td><td className="num">{num(i.perda_percentual, 2)}</td><td>{i.substituto}</td></tr>)}</tbody></table></div>
        <h2>Explosão (para {num(sel.quantidade_base, 4)} {sel.unidade})</h2>
        <div className="tabela"><table><thead><tr><th>Nível</th><th>Componente</th><th className="num">Quantidade bruta</th><th>Un</th><th>Fabricado</th></tr></thead>
          <tbody>{sel.explosao.map((x: any, k: number) => <tr key={k}><td>{'· '.repeat(x.nivel - 1)}{x.nivel}</td><td>{x.componente}</td><td className="num">{num(x.quantidade, 4)}</td><td>{x.unidade}</td><td>{x.fabricado ? 'sim' : ''}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Ficha v${form.versao}` : 'Nova ficha técnica'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['comp', 'Componentes']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Produto acabado *<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label>Validade início<input type="date" value={form.validade_inicio} onChange={e => setForm({ ...form, validade_inicio: e.target.value })} /></label>
          <label>Validade fim<input type="date" value={form.validade_fim} onChange={e => setForm({ ...form, validade_fim: e.target.value })} /></label>
          <label>Quantidade base<input type="number" step="any" value={form.quantidade_base} onChange={e => setForm({ ...form, quantidade_base: e.target.value })} /></label>
          <label>Unidade<input value={form.unidade} onChange={e => setForm({ ...form, unidade: e.target.value })} /></label>
          <label>Rendimento (%)<input type="number" step="0.01" value={form.rendimento_esperado} onChange={e => setForm({ ...form, rendimento_esperado: e.target.value })} /></label>
          <label>Método<Opcoes valor={form.metodo_producao} onChange={v => setForm({ ...form, metodo_producao: v })} opcoes={['DISCRETA', 'LOTE', 'CONTINUA']} /></label>
          <label className="span2">Planta<input value={form.planta} onChange={e => setForm({ ...form, planta: e.target.value })} /></label>
          <label className="span4">Observação<textarea rows={2} value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ componente_id: '', quantidade: '', unidade: 'UN', perda_percentual: 0, substituto_id: '' }}
          colunas={[{ campo: 'componente_id', rotulo: 'Componente', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Qtd por base', tipo: 'numero' }, { campo: 'unidade', rotulo: 'Un' }, { campo: 'perda_percentual', rotulo: 'Perda %', tipo: 'numero' }, { campo: 'substituto_id', rotulo: 'Substituto', tipo: 'produto' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

export function RoteirosFabricacao() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ produto_id: '', status: '' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/roteiros?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/producao/roteiros/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/producao/roteiros/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/roteiros/${form.id}` : '/producao/roteiros', { method: form.id ? 'PUT' : 'POST', body: {
    produto_id: n(form.produto_id), validade_inicio: form.validade_inicio, quantidade_referencia: Number(form.quantidade_referencia), observacao: form.observacao || null,
    operacoes: form.operacoes.map((o: any) => ({ sequencia: Number(o.sequencia), descricao: o.descricao, centro_trabalho_id: n(o.centro_trabalho_id), tempo_setup: Number(o.tempo_setup || 0), tempo_ciclo: Number(o.tempo_ciclo || 0), inspecao: !!o.inspecao })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Roteiro de fabricação</h1>{pode('PRD_ROTEIROS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ produto_id: '', validade_inicio: hoje(), quantidade_referencia: 1, observacao: '', operacoes: [{ sequencia: 10, descricao: '', centro_trabalho_id: '', tempo_setup: 0, tempo_ciclo: 0, inspecao: false }] }) }}>Novo roteiro</button>}</div>
      <div className="filtros"><label>Produto<Sel itens={cad.produtos} value={filtro.produto_id} vazio="Todos" rotulo={cad.rotProduto} onChange={v => setFiltro({ ...filtro, produto_id: v })} /></label>
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'ATIVO', 'OBSOLETO']} /></div>
      <p className="muted">Operações em sequência por centro de trabalho; setup em horas por lote e ciclo em horas por quantidade de referência. Operação marcada como ponto de controle só conclui com inspeção em processo aprovada.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Produto</th><th>Versão</th><th>Validade</th><th className="num">Qtd referência</th><th className="num">Operações</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}`} onClick={() => abrir(r.id)}><td>{r.produto}</td><td>v{r.versao}</td><td>{dataBR(r.validade_inicio)}</td><td className="num">{num(r.quantidade_referencia, 4)}</td><td className="num">{r.operacoes.length}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum roteiro.</div>}</div>
      {sel && <>
        <h2>{sel.produto} · v{sel.versao}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PRD_ROTEIROS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, observacao: sel.observacao ?? '', operacoes: sel.operacoes.map((o: any) => ({ sequencia: o.sequencia, descricao: o.descricao, centro_trabalho_id: o.centro_trabalho_id, tempo_setup: o.tempo_setup, tempo_ciclo: o.tempo_ciclo, inspecao: o.inspecao })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRD_ROTEIROS', 'ativar') && <button className="primario" onClick={() => acao('ativar')}>Ativar</button>}
          {sel.status === 'ATIVO' && pode('PRD_ROTEIROS', 'incluir') && <button onClick={() => acao('nova-versao')}>Nova versão</button>}
          {sel.status === 'ATIVO' && pode('PRD_ROTEIROS', 'ativar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo:'); if (m) acao('obsoletar', { motivo: m }) }}>Tornar obsoleto</button>}
          {sel.status === 'RASCUNHO' && pode('PRD_ROTEIROS', 'excluir') && <button className="perigo" onClick={async () => (await confirmar('Excluir o roteiro?')) && tentar(() => api(`/producao/roteiros/${sel.id}`, { method: 'DELETE' }), setErro, () => { setSel(null); carregar() })}>Excluir</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Seq.</th><th>Operação</th><th>Centro</th><th className="num">Setup (h)</th><th className="num">Ciclo (h)</th><th className="num">Custo/h</th><th>Ponto de controle</th></tr></thead>
          <tbody>{sel.operacoes.map((o: any) => <tr key={o.id}><td>{o.sequencia}</td><td>{o.descricao}</td><td>{o.centro_trabalho}</td><td className="num">{num(o.tempo_setup, 4)}</td><td className="num">{num(o.tempo_ciclo, 4)}</td><td className="num">{brl(o.custo_hora)}</td><td>{o.inspecao ? 'sim' : ''}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Roteiro v${form.versao}` : 'Novo roteiro'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['ops', 'Operações']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Produto *<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label>Validade início<input type="date" value={form.validade_inicio} onChange={e => setForm({ ...form, validade_inicio: e.target.value })} /></label>
          <label>Qtd de referência<input type="number" step="any" value={form.quantidade_referencia} onChange={e => setForm({ ...form, quantidade_referencia: e.target.value })} /></label>
          <label className="span4">Observação<textarea rows={2} value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.operacoes} setLinhas={l => setForm({ ...form, operacoes: l })} nova={{ sequencia: (form.operacoes.length + 1) * 10, descricao: '', centro_trabalho_id: '', tempo_setup: 0, tempo_ciclo: 0, inspecao: false }}
          colunas={[{ campo: 'sequencia', rotulo: 'Seq.', tipo: 'numero' }, { campo: 'descricao', rotulo: 'Operação' }, { campo: 'centro_trabalho_id', rotulo: 'Centro', itens: apoio.centros, rotulo_item: apoio.rotCentro }, { campo: 'tempo_setup', rotulo: 'Setup (h)', tipo: 'numero' }, { campo: 'tempo_ciclo', rotulo: 'Ciclo (h)', tipo: 'numero' }, { campo: 'inspecao', rotulo: 'Ponto de controle', tipo: 'check' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0248 MPS e ERP-0247 MRP --------------------------------------------------------------------------

export function PlanoMestre() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/producao/mps${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/producao/mps/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/producao/mps/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const segunda = () => { const d = new Date(); d.setDate(d.getDate() + ((8 - d.getDay()) % 7 || 7)); return d.toISOString().slice(0, 10) }
  const salvar = () => tentar(() => api(form.id ? `/producao/mps/${form.id}` : '/producao/mps', { method: form.id ? 'PUT' : 'POST', body: {
    produto_id: n(form.produto_id), local_id: n(form.local_id), familia: form.familia || null, planta: form.planta || null, centro_gargalo_id: n(form.centro_gargalo_id), observacao: form.observacao || null,
    semanas: form.semanas.map((s: any) => ({ semana: s.semana, demanda_prevista: Number(s.demanda_prevista || 0), quantidade_fabricar: Number(s.quantidade_fabricar || 0) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Plano mestre de produção (MPS)</h1>{pode('PRD_MPS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ produto_id: '', local_id: cad.locais[0]?.id ?? '', familia: '', planta: '', centro_gargalo_id: '', observacao: '', semanas: [{ semana: segunda(), demanda_prevista: '', quantidade_fabricar: '' }] }) }}>Novo plano</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RASCUNHO', 'FIRME', 'ENCERRADO', 'CANCELADO']} /></div>
      <p className="muted">Plano semanal do acabado: demanda prevista e confirmada (pedidos), quantidade a fabricar, estoque projetado e carga no centro gargalo × capacidade. Firmar recusa semana com carga acima da capacidade; o MPS firme entra no MRP.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Produto</th><th>Local</th><th>Família</th><th>Gargalo</th><th className="num">Semanas</th><th className="num">A fabricar</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(m => <tr key={m.id} className={`clicavel${sel?.id === m.id ? ' selecionada' : ''}`} onClick={() => abrir(m.id)}><td>{m.numero}</td><td>{m.produto}</td><td>{m.local}</td><td>{m.familia}</td><td>{m.centro_gargalo}</td><td className="num">{m.semanas.length}</td><td className="num">{num(m.semanas.reduce((s: number, x: any) => s + Number(x.quantidade_fabricar), 0), 2)}</td><td><Situacao s={m.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum plano mestre.</div>}</div>
      {sel && <>
        <h2>MPS {sel.numero} · {sel.produto} · estoque inicial {num(sel.estoque_inicial, 2)}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PRD_MPS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, familia: sel.familia ?? '', planta: sel.planta ?? '', centro_gargalo_id: sel.centro_gargalo_id ?? '', observacao: sel.observacao ?? '', semanas: sel.semanas.map((s: any) => ({ semana: s.semana, demanda_prevista: s.demanda_prevista, quantidade_fabricar: s.quantidade_fabricar })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRD_MPS', 'firmar') && <button className="primario" onClick={() => acao('firmar')}>Firmar</button>}
          {sel.status === 'FIRME' && pode('PRD_MPS', 'encerrar') && <button onClick={async () => (await confirmar('Encerrar o plano?')) && acao('encerrar')}>Encerrar</button>}
          {['RASCUNHO', 'FIRME'].includes(sel.status) && pode('PRD_MPS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Semana</th><th className="num">Demanda prevista</th><th className="num">Confirmada</th><th className="num">A fabricar</th><th className="num">Realizado</th><th className="num">Estoque projetado</th><th className="num">Carga (h)</th><th className="num">Capacidade (h)</th></tr></thead>
          <tbody>{sel.semanas.map((s: any) => <tr key={s.id} className={Number(s.carga_horas) > Number(s.capacidade_disponivel) && Number(s.capacidade_disponivel) > 0 || Number(s.estoque_projetado) < 0 ? 'alerta' : ''}><td>{dataBR(s.semana)}</td><td className="num">{num(s.demanda_prevista, 2)}</td><td className="num">{num(s.demanda_confirmada, 2)}</td><td className="num">{num(s.quantidade_fabricar, 2)}</td><td className="num">{num(sel.realizado[s.semana] ?? 0, 2)}</td><td className="num">{num(s.estoque_projetado, 2)}</td><td className="num">{num(s.carga_horas, 1)}</td><td className="num">{num(s.capacidade_disponivel, 1)}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `MPS ${form.numero}` : 'Novo plano mestre'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['sem', 'Semanas']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Produto acabado *<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label className="span2">Local do acabado *<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Família<input value={form.familia} onChange={e => setForm({ ...form, familia: e.target.value })} /></label>
          <label>Planta<input value={form.planta} onChange={e => setForm({ ...form, planta: e.target.value })} /></label>
          <label className="span2">Centro gargalo<Sel itens={apoio.centros} value={form.centro_gargalo_id} rotulo={apoio.rotCentro} vazio="(pelo roteiro)" onChange={v => setForm({ ...form, centro_gargalo_id: v })} /></label>
          <label className="span4">Observação<textarea rows={2} value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.semanas} setLinhas={l => setForm({ ...form, semanas: l })} nova={{ semana: '', demanda_prevista: '', quantidade_fabricar: '' }}
          colunas={[{ campo: 'semana', rotulo: 'Semana (segunda)', tipo: 'data' }, { campo: 'demanda_prevista', rotulo: 'Demanda prevista', tipo: 'numero' }, { campo: 'quantidade_fabricar', rotulo: 'A fabricar', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

export function PlanejamentoMrp() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/producao/mrp${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [param, setParam] = useState<any>(null)
  const [marcadas, setMarcadas] = useState<number[]>([])
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/producao/mrp/${id}`).then(r => { setSel(r); setMarcadas([]) }).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/producao/mrp/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); setMarcadas([]); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/mrp/${form.id}` : '/producao/mrp', { method: form.id ? 'PUT' : 'POST', body: {
    ...form, local_id: n(form.local_id), data_base: form.data_base || null, horizonte_dias: Number(form.horizonte_dias), observacao: form.observacao || null,
    demandas: form.demandas.map((d: any) => ({ produto_id: n(d.produto_id), origem: 'PREVISAO', quantidade: Number(d.quantidade), data: d.data, referencia: d.referencia || null })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const abrirParam = (produto_id: string) => { if (produto_id) api(`/producao/planejamento/${produto_id}`).then(setParam).catch(e => setErro(e.message)) }
  return (
    <>
      <div className="topo"><h1>Planejamento de materiais (MRP)</h1>
        {pode('PRD_MRP', 'alterar') && <button onClick={() => setParam({ produto_id: '' })}>Parâmetros por produto</button>}
        {pode('PRD_MRP', 'calcular') && <button className="primario" onClick={() => { setAba('id'); setForm({ local_id: cad.locais[0]?.id ?? '', data_base: hoje(), horizonte_dias: 30, considerar_pedidos: true, considerar_mps: true, considerar_ordens: true, considerar_compras: true, observacao: '', demandas: [] }) }}>Rodar MRP</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['CALCULADO', 'CONVERTIDO', 'CANCELADO']} /></div>
      <p className="muted">Pelo código de nível mais baixo: necessidade bruta (pedidos, previsão, MPS firme e componentes das OPs não liberadas) − disponível − recebimentos (OPs, compras e trânsito pelo ATP do estoque) + estoque de segurança = líquida, ajustada ao lote e deslocada pelo lead time. A conversão gera OP planejada (fabricar) e requisição de compra (comprar).</p>
      {erro && !form && !param && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Data base</th><th className="num">Horizonte</th><th>Local</th><th>Considera</th><th className="num">Sugeridas</th><th className="num">Atrasadas</th><th>Usuário</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(m => <tr key={m.id} className={`clicavel${sel?.id === m.id ? ' selecionada' : ''}`} onClick={() => abrir(m.id)}><td>{m.numero}</td><td>{dataBR(m.data_base)}</td><td className="num">{m.horizonte_dias} d</td><td>{m.local}</td><td>{[m.considerar_pedidos && 'pedidos', m.considerar_mps && 'MPS', m.considerar_ordens && 'OPs', m.considerar_compras && 'compras'].filter(Boolean).join(', ')}</td><td className="num">{m.sugeridas}</td><td className="num">{m.atrasadas || ''}</td><td>{m.usuario}</td><td><Situacao s={m.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma rodada do MRP.</div>}</div>
      {sel && <>
        <h2>MRP {sel.numero}{sel.requisicao_id && ` · requisição de compra #${sel.requisicao_id}`}</h2>
        {sel.status === 'CALCULADO' && <div className="botoes">
          {pode('PRD_MRP', 'calcular') && <button onClick={() => { setAba('id'); setForm({ ...sel, observacao: sel.observacao ?? '', demandas: sel.demandas.filter((d: any) => d.origem === 'PREVISAO').map((d: any) => ({ produto_id: d.produto_id, quantidade: d.quantidade, data: d.data, referencia: d.referencia ?? '' })) }) }}>Recalcular</button>}
          {pode('PRD_MRP', 'converter') && <button className="primario" onClick={async () => (await confirmar(marcadas.length ? `Converter ${marcadas.length} recomendação(ões)?` : 'Converter todas as sugeridas?')) && acao('converter', { recomendacoes: marcadas })}>Converter {marcadas.length ? 'marcadas' : 'todas'}</button>}
          {pode('PRD_MRP', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>}
        <div className="tabela"><table><thead><tr><th /><th>Nível</th><th>Produto</th><th>Ação</th><th>Fonte</th><th className="num">Bruta</th><th className="num">Disponível</th><th className="num">Recebimentos</th><th className="num">Segurança</th><th className="num">Líquida</th><th className="num">Sugerida</th><th>Necessária</th><th>Liberar em</th><th>Situação</th><th /></tr></thead>
          <tbody>{sel.recomendacoes.map((r: any) => <tr key={r.id} className={r.atrasada && r.status === 'SUGERIDA' ? 'alerta' : ''}>
            <td>{r.status === 'SUGERIDA' && sel.status === 'CALCULADO' && <input type="checkbox" checked={marcadas.includes(r.id)} onChange={e => setMarcadas(e.target.checked ? [...marcadas, r.id] : marcadas.filter(x => x !== r.id))} />}</td>
            <td>{r.nivel}</td><td>{r.produto}</td><td>{r.origem}</td><td>{r.fonte}</td><td className="num">{num(r.necessidade_bruta, 2)}</td><td className="num">{num(r.estoque_disponivel, 2)}</td><td className="num">{num(r.recebimento_planejado, 2)}</td><td className="num">{num(r.estoque_seguranca, 2)}</td><td className="num">{num(r.necessidade_liquida, 2)}</td><td className="num">{num(r.quantidade_sugerida, 2)} ({r.politica_lote})</td><td>{dataBR(r.data_necessaria)}</td><td>{dataBR(r.data_liberacao)}{r.atrasada && ' (atrasada)'}</td><td><Situacao s={r.status} />{r.ordem_numero && ` OP ${r.ordem_numero}`}</td>
            <td>{r.status === 'SUGERIDA' && sel.status === 'CALCULADO' && pode('PRD_MRP', 'converter') && <button className="pequeno" onClick={() => acao(`recomendacoes/${r.id}/descartar`)}>Descartar</button>}</td></tr>)}</tbody></table></div>
        {sel.demandas.length > 0 && <><h2>Demandas independentes</h2><div className="tabela"><table><thead><tr><th>Produto</th><th>Origem</th><th className="num">Quantidade</th><th>Data</th><th>Referência</th></tr></thead>
          <tbody>{sel.demandas.map((d: any) => <tr key={d.id}><td>{d.produto}</td><td>{d.origem}</td><td className="num">{num(d.quantidade, 2)}</td><td>{dataBR(d.data)}</td><td>{d.referencia}</td></tr>)}</tbody></table></div></>}
        <Eventos eventos={sel.eventos} />
      </>}
      {param && <Modal estreito titulo="Parâmetros de planejamento" onFechar={() => setParam(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Produto<Sel itens={cad.produtos} value={param.produto_id} rotulo={cad.rotProduto} onChange={v => abrirParam(v)} /></label>
          {param.id !== undefined && <>
            <label className="span2">Origem<Opcoes valor={param.origem} onChange={v => setParam({ ...param, origem: v })} opcoes={['AUTO', 'FABRICAR', 'COMPRAR']} /></label>
            <label className="span2">Política de lote<Opcoes valor={param.politica_lote} onChange={v => setParam({ ...param, politica_lote: v })} opcoes={['L4L', 'FIXO', 'MINIMO']} /></label>
            <label>Lote<input type="number" step="any" value={param.lote} onChange={e => setParam({ ...param, lote: e.target.value })} /></label>
            <label>Múltiplo<input type="number" step="any" value={param.lote_multiplo} onChange={e => setParam({ ...param, lote_multiplo: e.target.value })} /></label>
            <label>Lead time (dias)<input type="number" value={param.lead_time_dias} onChange={e => setParam({ ...param, lead_time_dias: e.target.value })} /></label>
            <label>Estoque de segurança<input type="number" step="any" value={param.estoque_seguranca} onChange={e => setParam({ ...param, estoque_seguranca: e.target.value })} /></label>
            <label className="span4">Família<input value={param.familia ?? ''} onChange={e => setParam({ ...param, familia: e.target.value })} /></label></>}
        </div>
        <div className="botoes"><button onClick={() => setParam(null)}>Fechar</button>{param.id !== undefined && <button className="primario" onClick={() => tentar(() => api(`/producao/planejamento/${param.produto_id}`, { method: 'PUT', body: { origem: param.origem, politica_lote: param.politica_lote, lote: Number(param.lote || 0), lote_multiplo: Number(param.lote_multiplo || 0), lead_time_dias: Number(param.lead_time_dias || 0), estoque_seguranca: Number(param.estoque_seguranca || 0), familia: param.familia || null } }), setErro, () => setParam(null))}>Salvar</button>}</div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Recalcular MRP ${form.numero}` : 'Rodar MRP'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['dem', 'Previsão de demanda']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Local considerado *<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Data base<input type="date" value={form.data_base ?? ''} onChange={e => setForm({ ...form, data_base: e.target.value })} /></label>
          <label>Horizonte (dias)<input type="number" value={form.horizonte_dias} onChange={e => setForm({ ...form, horizonte_dias: e.target.value })} /></label>
          {[['considerar_pedidos', 'Pedidos de venda'], ['considerar_mps', 'MPS firme'], ['considerar_ordens', 'OPs abertas'], ['considerar_compras', 'Compras e trânsito']].map(([c, r]) =>
            <label key={c} className="check"><input type="checkbox" checked={form[c]} onChange={e => setForm({ ...form, [c]: e.target.checked })} /> {r}</label>)}
          <label className="span4">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.demandas} setLinhas={l => setForm({ ...form, demandas: l })} nova={{ produto_id: '', quantidade: '', data: hoje(7), referencia: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }, { campo: 'data', rotulo: 'Data', tipo: 'data' }, { campo: 'referencia', rotulo: 'Referência' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Calcular</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0249 Ordem de produção ----------------------------------------------------------------------------

export function OrdensProducao() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ status: 'PLANEJADA,FIRME,LIBERADA,EM_PROCESSO', produto_id: '' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/ordens?${qs(filtro)}`)
  const [centros, setCentros] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { api('/contabil/centros-custo').then(setCentros).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/producao/ordens/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/producao/ordens/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/ordens/${form.id}` : '/producao/ordens', { method: form.id ? 'PUT' : 'POST', body: {
    produto_id: n(form.produto_id), quantidade: Number(form.quantidade), ficha_id: n(form.ficha_id), roteiro_id: n(form.roteiro_id), planta: form.planta || null, data_inicio_prevista: form.data_inicio_prevista, data_fim_prevista: form.data_fim_prevista,
    local_origem_id: n(form.local_origem_id), local_destino_id: n(form.local_destino_id), centro_custo_id: n(form.centro_custo_id), prioridade: form.prioridade, observacao: form.observacao || null } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const nova = () => ({ produto_id: '', quantidade: '', ficha_id: '', roteiro_id: '', planta: '', data_inicio_prevista: hoje(), data_fim_prevista: hoje(7), local_origem_id: cad.locais[0]?.id ?? '', local_destino_id: cad.locais[0]?.id ?? '', centro_custo_id: '', prioridade: 'NORMAL', observacao: '' })
  return (
    <>
      <div className="topo"><h1>Ordem de produção</h1>{pode('PRD_ORDENS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm(nova()) }}>Nova OP</button>}</div>
      <div className="filtros"><label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="PLANEJADA,FIRME,LIBERADA,EM_PROCESSO">Abertas</option><option value="">Todas</option>{STATUS_OP.map(s => <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>)}</select></label>
        <label>Produto<Sel itens={cad.produtos} value={filtro.produto_id} vazio="Todos" rotulo={cad.rotProduto} onChange={v => setFiltro({ ...filtro, produto_id: v })} /></label></div>
      <p className="muted">Planejada → firme (congela o custo padrão) → liberada (reserva os componentes no estoque) → em processo (consumo/apontamento) → concluída (entrada do acabado) → encerrada (variação). Cancelar só sem consumo nem apontamento.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>OP</th><th>Produto</th><th className="num">Quantidade</th><th className="num">Apontada</th><th className="num">Produzida</th><th className="num">Refugo</th><th>Início</th><th>Fim previsto</th><th>Prioridade</th><th>Origem</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className={`clicavel${sel?.id === o.id ? ' selecionada' : ''}${o.atrasada ? ' alerta' : ''}`} onClick={() => abrir(o.id)}><td>{o.numero}</td><td>{o.produto}</td><td className="num">{num(o.quantidade, 2)} {o.unidade}</td><td className="num">{num(o.quantidade_apontada, 2)}</td><td className="num">{num(o.quantidade_produzida, 2)}</td><td className="num">{num(o.quantidade_refugo, 2)}</td><td>{dataBR(o.data_inicio_prevista)}</td><td>{dataBR(o.data_fim_prevista)}{o.atrasada && ' (atrasada)'}</td><td>{o.prioridade}</td><td>{o.origem}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma ordem.</div>}</div>
      {sel && <>
        <h2>OP {sel.numero} · {sel.produto} · custo padrão {num(sel.custo_padrao_unitario, 4)}/un{sel.motivo_cancelamento && ` · ${sel.motivo_cancelamento}`}</h2>
        <div className="botoes">
          {sel.status === 'PLANEJADA' && pode('PRD_ORDENS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...nova(), ...sel, ficha_id: sel.ficha_id ?? '', roteiro_id: sel.roteiro_id ?? '', planta: sel.planta ?? '', centro_custo_id: sel.centro_custo_id ?? '', observacao: sel.observacao ?? '' }) }}>Alterar</button>}
          {sel.status === 'PLANEJADA' && pode('PRD_ORDENS', 'firmar') && <button className="primario" onClick={() => acao('firmar')}>Firmar</button>}
          {sel.status === 'FIRME' && pode('PRD_ORDENS', 'liberar') && <><button className="primario" onClick={() => acao('liberar', { parcial: false })}>Liberar</button><button onClick={async () => (await confirmar('Liberar reservando só o disponível?')) && acao('liberar', { parcial: true })}>Liberar parcial</button></>}
          {['LIBERADA', 'EM_PROCESSO'].includes(sel.status) && pode('PRD_ORDENS', 'concluir') && <button onClick={async () => (await confirmar('Concluir a OP com o produzido até agora?')) && acao('concluir')}>Concluir</button>}
          {['PLANEJADA', 'FIRME', 'LIBERADA'].includes(sel.status) && pode('PRD_ORDENS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">Origem {sel.local_origem} → destino {sel.local_destino}{sel.planta && ` · planta ${sel.planta}`} · padrão: material {brl(sel.custo_padrao_material)}, MO {brl(sel.custo_padrao_mao_obra)}, CIF {brl(sel.custo_padrao_indireto)}</p>
        <h2>Componentes</h2>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Previsto</th><th className="num">Reservado</th><th className="num">Consumido</th><th className="num">Perda %</th><th className="num">Custo padrão/un</th><th className="num">Custo real</th></tr></thead>
          <tbody>{sel.componentes.map((c: any) => <tr key={c.id} className={Number(c.quantidade_consumida) > Number(c.quantidade_prevista) ? 'alerta' : ''}><td>{c.produto}</td><td className="num">{num(c.quantidade_prevista, 4)}</td><td className="num">{num(c.quantidade_reservada, 4)}</td><td className="num">{num(c.quantidade_consumida, 4)}</td><td className="num">{num(c.perda_percentual, 2)}</td><td className="num">{num(c.custo_padrao_unitario, 4)}</td><td className="num">{brl(c.custo_real)}</td></tr>)}</tbody></table></div>
        <h2>Operações</h2>
        <div className="tabela"><table><thead><tr><th>Seq.</th><th>Operação</th><th>Centro</th><th className="num">Horas previstas</th><th className="num">Realizadas</th><th className="num">Boa</th><th className="num">Refugo</th><th>Controle</th><th>Situação</th></tr></thead>
          <tbody>{sel.operacoes.map((o: any) => <tr key={o.id}><td>{o.sequencia}</td><td>{o.descricao}</td><td>{o.centro_trabalho}</td><td className="num">{num(o.horas_previstas, 2)}</td><td className="num">{num(o.horas_realizadas, 2)}</td><td className="num">{num(o.quantidade_boa, 2)}</td><td className="num">{num(o.quantidade_refugo, 2)}</td><td>{o.inspecao ? (o.inspecao_aprovada ? 'inspecionada' : 'exige inspeção') : ''}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table>
          {sel.operacoes.length === 0 && <div className="vazio">Sem roteiro: aponte pelo centro de trabalho.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `OP ${form.numero}` : 'Nova ordem de produção'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['cont', 'Contábil e rateios']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Produto acabado *<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label>Quantidade *<input type="number" step="any" value={form.quantidade} onChange={e => setForm({ ...form, quantidade: e.target.value })} /></label>
          <label>Prioridade<Opcoes valor={form.prioridade} onChange={v => setForm({ ...form, prioridade: v })} opcoes={['BAIXA', 'NORMAL', 'ALTA', 'URGENTE']} /></label>
          <label>Início previsto<input type="date" value={form.data_inicio_prevista} onChange={e => setForm({ ...form, data_inicio_prevista: e.target.value })} /></label>
          <label>Fim previsto<input type="date" value={form.data_fim_prevista} onChange={e => setForm({ ...form, data_fim_prevista: e.target.value })} /></label>
          <label>Ficha (id)<input type="number" placeholder="ativa vigente" value={form.ficha_id} onChange={e => setForm({ ...form, ficha_id: e.target.value })} /></label>
          <label>Roteiro (id)<input type="number" placeholder="ativo vigente" value={form.roteiro_id} onChange={e => setForm({ ...form, roteiro_id: e.target.value })} /></label>
          <label className="span2">Almoxarifado de insumos *<Sel itens={cad.locais} value={form.local_origem_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_origem_id: v })} /></label>
          <label className="span2">Depósito do acabado *<Sel itens={cad.locais} value={form.local_destino_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_destino_id: v })} /></label>
          <label className="span2">Planta<input value={form.planta} onChange={e => setForm({ ...form, planta: e.target.value })} /></label>
          <label className="span4">Observação<textarea rows={2} value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div> : <div className="form"><label className="span2">Centro de custo<Sel itens={centros} value={form.centro_custo_id} rotulo={c => `${c.codigo} - ${c.descricao}`} onChange={v => setForm({ ...form, centro_custo_id: v })} /></label></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0250 Requisição de materiais ---------------------------------------------------------------------

export function RequisicoesMateriais() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ ordem_id: '', status: '' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/requisicoes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const op = useOrdem(form?.ordem_id ?? '')
  const abrir = (id: number) => api(`/producao/requisicoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/producao/requisicoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/requisicoes/${form.id}` : '/producao/requisicoes', { method: form.id ? 'PUT' : 'POST', body: {
    ordem_id: n(form.ordem_id), tipo: form.tipo, local_id: n(form.local_id), local_aplicacao: form.local_aplicacao || null, data_retirada: form.data_retirada || null, operador: form.operador || null, justificativa_excesso: form.justificativa_excesso || null,
    itens: form.itens.map((i: any) => ({ componente_id: n(i.componente_id), quantidade: Number(i.quantidade), lote_id: n(i.lote_id) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Requisição de materiais (produção)</h1>{pode('PRD_REQUISICOES', 'incluir') && <button className="primario" onClick={() => setForm({ ordem_id: filtro.ordem_id, tipo: 'REQUISICAO', local_id: '', local_aplicacao: '', data_retirada: hoje(), operador: '', justificativa_excesso: '', itens: [{ componente_id: '', quantidade: '' }] })}>Nova requisição</button>}</div>
      <div className="filtros"><label>OP<Sel itens={apoio.ordens} value={filtro.ordem_id} vazio="Todas" rotulo={apoio.rotOrdem} onChange={v => setFiltro({ ...filtro, ordem_id: v })} /></label>
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ABERTA', 'ATENDIDA', 'ESTORNADA', 'CANCELADA']} /></div>
      <p className="muted">Atender baixa do almoxarifado consumindo a reserva da própria OP (custo médio) e contabiliza D elaboração / C materiais. Acima do previsto além da tolerância exige justificativa; a devolução volta ao estoque pelo custo consumido.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>OP</th><th>Tipo</th><th>Almoxarifado</th><th>Aplicação</th><th>Retirada</th><th>Operador</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}`} onClick={() => abrir(r.id)}><td>{r.numero}</td><td>{r.ordem_numero}</td><td>{r.tipo}</td><td>{r.local}</td><td>{r.local_aplicacao}</td><td>{dataBR(r.data_retirada)}</td><td>{r.operador}</td><td className="num">{brl(r.valor_total)}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma requisição.</div>}</div>
      {sel && <>
        <h2>{sel.tipo === 'REQUISICAO' ? 'Requisição' : 'Devolução'} {sel.numero} · OP {sel.ordem_numero}{sel.justificativa_excesso && ` · excesso: ${sel.justificativa_excesso}`}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {sel.status === 'ABERTA' && pode('PRD_REQUISICOES', 'atender') && <button className="primario" onClick={async () => (await confirmar('Atender (movimenta o estoque)?')) && acao('atender')}>Atender</button>}
          {sel.status === 'ABERTA' && pode('PRD_REQUISICOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.status === 'ATENDIDA' && sel.tipo === 'REQUISICAO' && pode('PRD_REQUISICOES', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) acao('estornar', { motivo: m }) }}>Estornar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Requerida</th><th className="num">Liberada</th><th className="num">Custo unitário</th><th className="num">Valor</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.produto}</td><td className="num">{num(i.quantidade_requerida, 4)}</td><td className="num">{num(i.quantidade_liberada, 4)}</td><td className="num">{num(i.custo_unitario, 4)}</td><td className="num">{brl(i.valor)}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Requisição ${form.numero}` : 'Nova requisição de materiais'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">OP *<Sel itens={apoio.ordens.filter(o => ['LIBERADA', 'EM_PROCESSO'].includes(o.status))} value={form.ordem_id} rotulo={apoio.rotOrdem} onChange={v => setForm({ ...form, ordem_id: v, itens: [{ componente_id: '', quantidade: '' }] })} /></label>
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['REQUISICAO', 'DEVOLUCAO']} /></label>
          <label>Data de retirada<input type="date" value={form.data_retirada} onChange={e => setForm({ ...form, data_retirada: e.target.value })} /></label>
          <label className="span2">Almoxarifado<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} vazio="(o da OP)" onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Local de aplicação<input value={form.local_aplicacao} onChange={e => setForm({ ...form, local_aplicacao: e.target.value })} /></label>
          <label>Operador<input value={form.operador} onChange={e => setForm({ ...form, operador: e.target.value })} /></label>
          <label className="span4">Justificativa do excesso<input value={form.justificativa_excesso} onChange={e => setForm({ ...form, justificativa_excesso: e.target.value })} /></label>
        </div>
        <Grade cad={cad} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ componente_id: '', quantidade: '' }}
          colunas={[{ campo: 'componente_id', rotulo: 'Componente da OP', itens: op?.componentes ?? [], rotulo_item: c => `${c.produto} (previsto ${num(c.quantidade_prevista, 4)}, consumido ${num(c.quantidade_consumida, 4)})` }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0251 Apontamento ---------------------------------------------------------------------------------

export function ApontamentosProducao() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ ordem_id: '', status: 'ATIVO' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/apontamentos?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const op = useOrdem(form?.ordem_id ?? '')
  const abrir = (id: number) => api(`/producao/apontamentos/${id}`).then(setSel).catch(e => setErro(e.message))
  const salvar = () => tentar(() => api(form.id ? `/producao/apontamentos/${form.id}` : '/producao/apontamentos', { method: form.id ? 'PUT' : 'POST', body: form.id
    ? { operador: form.operador, justificativa_perda: form.justificativa_perda || null, observacao: form.observacao || null }
    : { ordem_id: n(form.ordem_id), operacao_id: n(form.operacao_id), centro_trabalho_id: n(form.centro_trabalho_id), operador: form.operador, data_inicio: form.data_inicio, data_fim: form.data_fim, quantidade_boa: Number(form.quantidade_boa || 0),
      quantidade_refugo: Number(form.quantidade_refugo || 0), horas_maquina: form.horas_maquina === '' ? null : Number(form.horas_maquina), parada_minutos: Number(form.parada_minutos || 0), justificativa_perda: form.justificativa_perda || null,
      finaliza_operacao: form.finaliza_operacao, observacao: form.observacao || null, consumos: form.consumos.map((c: any) => ({ componente_id: n(c.componente_id), quantidade: Number(c.quantidade), lote_id: n(c.lote_id) })) } }),
    setErro, r => { setForm(null); setSel(r); carregar(); apoio.carregarOrdens() })
  return (
    <>
      <div className="topo"><h1>Apontamento de produção</h1>{pode('PRD_APONTAMENTOS', 'incluir') && <button className="primario" onClick={() => setForm({ ordem_id: filtro.ordem_id, operacao_id: '', centro_trabalho_id: '', operador: '', data_inicio: agora(-1), data_fim: agora(), quantidade_boa: '', quantidade_refugo: 0, horas_maquina: '', parada_minutos: 0, justificativa_perda: '', finaliza_operacao: false, observacao: '', consumos: [] })}>Novo apontamento</button>}</div>
      <div className="filtros"><label>OP<Sel itens={apoio.ordens} value={filtro.ordem_id} vazio="Todas" rotulo={apoio.rotOrdem} onChange={v => setFiltro({ ...filtro, ordem_id: v })} /></label>
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ATIVO', 'ESTORNADO']} vazio="Todos" /></div>
      <p className="muted">Horas líquidas = fim − início − parada; custo = horas × MO/h e horas máquina × CIF/h do centro. A quantidade boa de uma operação não passa da que saiu da anterior; refugo exige justificativa; ponto de controle só finaliza com inspeção aprovada. Consumo real acima da tolerância vai pela requisição.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>OP</th><th>Centro</th><th>Operador</th><th>Início</th><th>Fim</th><th className="num">Horas</th><th className="num">Boa</th><th className="num">Refugo</th><th className="num">MO</th><th className="num">CIF</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => abrir(a.id)}><td>{a.ordem_numero}</td><td>{a.centro_trabalho}</td><td>{a.operador}</td><td>{dh(a.data_inicio)}</td><td>{dh(a.data_fim)}</td><td className="num">{num(a.horas, 2)}</td><td className="num">{num(a.quantidade_boa, 2)}</td><td className="num">{num(a.quantidade_refugo, 2)}</td><td className="num">{brl(a.custo_mao_obra)}</td><td className="num">{brl(a.custo_indireto)}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum apontamento.</div>}</div>
      {sel && <>
        <h2>Apontamento · OP {sel.ordem_numero} · {sel.centro_trabalho}{sel.justificativa_perda && ` · perda: ${sel.justificativa_perda}`}{sel.motivo_estorno && ` · ${sel.motivo_estorno}`}</h2>
        {sel.status === 'ATIVO' && <div className="botoes">
          {pode('PRD_APONTAMENTOS', 'alterar') && <button onClick={() => setForm({ id: sel.id, operador: sel.operador, justificativa_perda: sel.justificativa_perda ?? '', observacao: sel.observacao ?? '' })}>Alterar</button>}
          {pode('PRD_APONTAMENTOS', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) tentar(() => api(`/producao/apontamentos/${sel.id}/estornar`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Estornar</button>}
        </div>}
        {sel.consumos.length > 0 && <div className="tabela"><table><thead><tr><th>Consumo</th><th className="num">Quantidade</th><th className="num">Custo unitário</th><th className="num">Valor</th></tr></thead>
          <tbody>{sel.consumos.map((c: any) => <tr key={c.id}><td>{c.produto}</td><td className="num">{num(c.quantidade, 4)}</td><td className="num">{num(c.custo_unitario, 4)}</td><td className="num">{brl(c.valor)}</td></tr>)}</tbody></table></div>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? 'Alterar apontamento' : 'Novo apontamento'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        {form.id ? <div className="form">
          <label className="span2">Operador<input value={form.operador} onChange={e => setForm({ ...form, operador: e.target.value })} /></label>
          <label className="span2">Justificativa da perda<input value={form.justificativa_perda} onChange={e => setForm({ ...form, justificativa_perda: e.target.value })} /></label>
          <label className="span4">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div> : <>
          <div className="form">
            <label className="span2">OP *<Sel itens={apoio.ordens.filter(o => ['LIBERADA', 'EM_PROCESSO'].includes(o.status))} value={form.ordem_id} rotulo={apoio.rotOrdem} onChange={v => setForm({ ...form, ordem_id: v, operacao_id: '', consumos: [] })} /></label>
            {op && op.operacoes.length > 0 ? <label className="span2">Etapa (operação) *<Sel itens={op.operacoes.filter((o: any) => o.status !== 'CONCLUIDA')} value={form.operacao_id} rotulo={o => `${o.sequencia} - ${o.descricao} (${o.centro_trabalho})`} onChange={v => setForm({ ...form, operacao_id: v })} /></label>
              : <label className="span2">Centro de trabalho *<Sel itens={apoio.centros} value={form.centro_trabalho_id} rotulo={apoio.rotCentro} onChange={v => setForm({ ...form, centro_trabalho_id: v })} /></label>}
            <label className="span2">Operador *<input value={form.operador} onChange={e => setForm({ ...form, operador: e.target.value })} /></label>
            <label>Início<input type="datetime-local" value={form.data_inicio} onChange={e => setForm({ ...form, data_inicio: e.target.value })} /></label>
            <label>Fim<input type="datetime-local" value={form.data_fim} onChange={e => setForm({ ...form, data_fim: e.target.value })} /></label>
            <label>Quantidade boa<input type="number" step="any" value={form.quantidade_boa} onChange={e => setForm({ ...form, quantidade_boa: e.target.value })} /></label>
            <label>Refugo<input type="number" step="any" value={form.quantidade_refugo} onChange={e => setForm({ ...form, quantidade_refugo: e.target.value })} /></label>
            <label>Horas máquina<input type="number" step="any" placeholder="= horas" value={form.horas_maquina} onChange={e => setForm({ ...form, horas_maquina: e.target.value })} /></label>
            <label>Parada (min)<input type="number" value={form.parada_minutos} onChange={e => setForm({ ...form, parada_minutos: e.target.value })} /></label>
            <label className="span2">Justificativa da perda<input value={form.justificativa_perda} onChange={e => setForm({ ...form, justificativa_perda: e.target.value })} /></label>
            <label className="check span2"><input type="checkbox" checked={form.finaliza_operacao} onChange={e => setForm({ ...form, finaliza_operacao: e.target.checked })} /> Finaliza a operação</label>
            <label className="span2">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
          </div>
          <h2>Consumo real (opcional)</h2>
          <Grade cad={cad} linhas={form.consumos} setLinhas={l => setForm({ ...form, consumos: l })} nova={{ componente_id: '', quantidade: '' }}
            colunas={[{ campo: 'componente_id', rotulo: 'Componente', itens: op?.componentes ?? [], rotulo_item: c => c.produto }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }]} /></>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0252 Paradas e perdas -------------------------------------------------------------------------------

export function ParadasProducao() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ status: '', centro_trabalho_id: '' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/paradas?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/producao/paradas/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/producao/paradas/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/paradas/${form.id}` : '/producao/paradas', { method: form.id ? 'PUT' : 'POST', body: {
    centro_trabalho_id: n(form.centro_trabalho_id), ordem_id: n(form.ordem_id), equipamento: form.equipamento || null, inicio: form.inicio, fim: form.fim || null, planejada: form.planejada, categoria_perda: form.categoria_perda,
    motivo_parada: form.motivo_parada, responsavel_tratamento: form.responsavel_tratamento || null, ocorrencias: form.ocorrencias.map((o: any) => ({ motivo: o.motivo, duracao_minutos: Number(o.duracao_minutos || 0), custo: Number(o.custo || 0) })) } }),
    setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Paradas e perdas</h1>{pode('PRD_PARADAS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ centro_trabalho_id: '', ordem_id: '', equipamento: '', inicio: agora(-1), fim: '', planejada: false, categoria_perda: 'DISPONIBILIDADE', motivo_parada: 'QUEBRA', responsavel_tratamento: '', ocorrencias: [] }) }}>Nova parada</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ABERTA', 'ENCERRADA', 'TRATADA', 'CANCELADA']} />
        <label>Centro<Sel itens={apoio.centros} value={filtro.centro_trabalho_id} vazio="Todos" rotulo={apoio.rotCentro} onChange={v => setFiltro({ ...filtro, centro_trabalho_id: v })} /></label></div>
      <p className="muted">Parada sem fim fica aberta; ao encerrar, o custo é a soma das ocorrências ou a duração × (MO + CIF por hora) do centro. A tratativa registra a ação para não repetir; parada não planejada reduz a disponibilidade no painel.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Centro</th><th>Equipamento</th><th>Motivo</th><th>Categoria</th><th>Início</th><th>Fim</th><th className="num">Minutos</th><th className="num">Custo</th><th>Planejada</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${sel?.id === p.id ? ' selecionada' : ''}`} onClick={() => abrir(p.id)}><td>{p.numero}</td><td>{p.centro_trabalho}</td><td>{p.equipamento}</td><td>{p.motivo_parada.replace(/_/g, ' ')}</td><td>{p.categoria_perda}</td><td>{dh(p.inicio)}</td><td>{dh(p.fim)}</td><td className="num">{p.duracao_minutos}</td><td className="num">{brl(p.custo)}</td><td>{p.planejada ? 'sim' : ''}</td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma parada.</div>}</div>
      {sel && <>
        <h2>Parada {sel.numero} · {sel.centro_trabalho}{sel.ordem_numero && ` · OP ${sel.ordem_numero}`}{sel.tratativa && ` · tratativa: ${sel.tratativa}`}</h2>
        <div className="botoes">
          {['ABERTA', 'ENCERRADA'].includes(sel.status) && pode('PRD_PARADAS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, ordem_id: sel.ordem_id ?? '', equipamento: sel.equipamento ?? '', inicio: String(sel.inicio).slice(0, 16), fim: sel.fim ? String(sel.fim).slice(0, 16) : '', responsavel_tratamento: sel.responsavel_tratamento ?? '', ocorrencias: sel.ocorrencias.map((o: any) => ({ motivo: o.motivo, duracao_minutos: o.duracao_minutos, custo: o.custo })) }) }}>Alterar</button>}
          {sel.status === 'ABERTA' && pode('PRD_PARADAS', 'encerrar') && <button className="primario" onClick={async () => { const f = await pedirTexto('Fim (AAAA-MM-DDTHH:MM):', agora()); if (f) acao('encerrar', { fim: f }) }}>Encerrar</button>}
          {sel.status === 'ENCERRADA' && pode('PRD_PARADAS', 'tratar') && <button className="primario" onClick={async () => { const r = await pedirTexto('Responsável pela tratativa:', sel.responsavel_tratamento ?? ''); const t = r && (await pedirTexto('Tratativa (mín. 5 caracteres):')); if (r && t) acao('tratar', { responsavel_tratamento: r, tratativa: t }) }}>Registrar tratativa</button>}
          {['ABERTA', 'ENCERRADA'].includes(sel.status) && pode('PRD_PARADAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Ocorrência</th><th className="num">Minutos</th><th className="num">Custo</th></tr></thead>
          <tbody>{sel.ocorrencias.map((o: any) => <tr key={o.id}><td>{o.motivo}</td><td className="num">{o.duracao_minutos}</td><td className="num">{brl(o.custo)}</td></tr>)}</tbody></table>
          {sel.ocorrencias.length === 0 && <div className="vazio">Sem ocorrências detalhadas.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Parada ${form.numero}` : 'Nova parada'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['oc', 'Ocorrências']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Centro de trabalho *<Sel itens={apoio.centros} value={form.centro_trabalho_id} rotulo={apoio.rotCentro} onChange={v => setForm({ ...form, centro_trabalho_id: v })} /></label>
          <label className="span2">OP<Sel itens={apoio.ordens} value={form.ordem_id} rotulo={apoio.rotOrdem} onChange={v => setForm({ ...form, ordem_id: v })} /></label>
          <label className="span2">Equipamento<input value={form.equipamento} onChange={e => setForm({ ...form, equipamento: e.target.value })} /></label>
          <label>Motivo<Opcoes valor={form.motivo_parada} onChange={v => setForm({ ...form, motivo_parada: v })} opcoes={MOTIVOS_PARADA} /></label>
          <label>Categoria de perda<Opcoes valor={form.categoria_perda} onChange={v => setForm({ ...form, categoria_perda: v })} opcoes={['DISPONIBILIDADE', 'PERFORMANCE', 'QUALIDADE']} /></label>
          <label>Início<input type="datetime-local" value={form.inicio} onChange={e => setForm({ ...form, inicio: e.target.value })} /></label>
          <label>Fim<input type="datetime-local" value={form.fim} onChange={e => setForm({ ...form, fim: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.planejada} onChange={e => setForm({ ...form, planejada: e.target.checked })} /> Planejada</label>
          <label>Responsável<input value={form.responsavel_tratamento} onChange={e => setForm({ ...form, responsavel_tratamento: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.ocorrencias} setLinhas={l => setForm({ ...form, ocorrencias: l })} nova={{ motivo: '', duracao_minutos: '', custo: '' }}
          colunas={[{ campo: 'motivo', rotulo: 'Motivo' }, { campo: 'duracao_minutos', rotulo: 'Minutos', tipo: 'numero' }, { campo: 'custo', rotulo: 'Custo', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0253 Inspeção em processo ---------------------------------------------------------------------------

export function InspecoesProcesso() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ ordem_id: '', resultado: '' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/inspecoes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [reg, setReg] = useState<any>(null)
  const op = useOrdem(form?.ordem_id ?? '')
  const abrir = (id: number) => api(`/producao/inspecoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any, depois?: () => void) => tentar(() => api(`/producao/inspecoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/inspecoes/${form.id}` : '/producao/inspecoes', { method: form.id ? 'PUT' : 'POST', body: {
    ordem_id: n(form.ordem_id), operacao_id: n(form.operacao_id), ponto_controle: form.ponto_controle, amostra: Number(form.amostra || 1), parametro_medido: form.parametro_medido || null, limite_especificacao: form.limite_especificacao || null,
    inspetor: form.inspetor || null, evidencia: form.evidencia || null, observacao: form.observacao || null,
    medicoes: form.medicoes.map((m: any) => ({ caracteristica: m.caracteristica, valor: n(m.valor), limite_inferior: n(m.limite_inferior), limite_superior: n(m.limite_superior) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Inspeção em processo</h1>{pode('PRD_INSPECOES', 'incluir') && <button className="primario" onClick={() => setForm({ ordem_id: filtro.ordem_id, operacao_id: '', ponto_controle: '', amostra: 1, parametro_medido: '', limite_especificacao: '', inspetor: '', evidencia: '', observacao: '', medicoes: [{ caracteristica: '', valor: '', limite_inferior: '', limite_superior: '' }] })}>Nova inspeção</button>}</div>
      <div className="filtros"><label>OP<Sel itens={apoio.ordens} value={filtro.ordem_id} vazio="Todas" rotulo={apoio.rotOrdem} onChange={v => setFiltro({ ...filtro, ordem_id: v })} /></label>
        <Lista rotulo="Resultado" valor={filtro.resultado} onChange={v => setFiltro({ ...filtro, resultado: v })} opcoes={['PENDENTE', 'APROVADO', 'REPROVADO', 'CANCELADO']} vazio="Todos" /></div>
      <p className="muted">Medições contra os limites: todas conformes aprovam; qualquer fora reprova e exige evidência. Operação marcada como ponto de controle no roteiro só finaliza com inspeção aprovada.</p>
      {erro && !form && !reg && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>OP</th><th>Etapa</th><th>Ponto de controle</th><th className="num">Amostra</th><th>Inspetor</th><th>Registrada</th><th>Resultado</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrir(i.id)}><td>{i.numero}</td><td>{i.ordem_numero}</td><td>{i.operacao}</td><td>{i.ponto_controle}</td><td className="num">{i.amostra}</td><td>{i.inspetor}</td><td>{dh(i.registrada_em)}</td><td><Situacao s={i.resultado} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma inspeção.</div>}</div>
      {sel && <>
        <h2>Inspeção {sel.numero} · OP {sel.ordem_numero} · {sel.operacao}{sel.evidencia && ` · evidência ${sel.evidencia}`}</h2>
        {sel.resultado === 'PENDENTE' && <div className="botoes">
          {pode('PRD_INSPECOES', 'registrar') && <button className="primario" onClick={() => setReg({ inspetor: sel.inspetor ?? '', evidencia: sel.evidencia ?? '', observacao: '', valores: Object.fromEntries(sel.medicoes.map((m: any) => [m.id, m.valor ?? ''])) })}>Registrar resultado</button>}
          {pode('PRD_INSPECOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>}
        <div className="tabela"><table><thead><tr><th>Característica</th><th className="num">Limite inferior</th><th className="num">Limite superior</th><th className="num">Valor</th><th>Conforme</th></tr></thead>
          <tbody>{sel.medicoes.map((m: any) => <tr key={m.id} className={m.conforme === false ? 'alerta' : ''}><td>{m.caracteristica}</td><td className="num">{m.limite_inferior ?? ''}</td><td className="num">{m.limite_superior ?? ''}</td><td className="num">{m.valor ?? ''}</td><td>{m.conforme === null ? '' : m.conforme ? 'sim' : 'não'}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {reg && <Modal estreito titulo={`Resultado da inspeção ${sel.numero}`} onFechar={() => setReg(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">{sel.medicoes.map((m: any) => <label key={m.id} className="span2">{m.caracteristica} ({m.limite_inferior ?? '—'} a {m.limite_superior ?? '—'})<input type="number" step="any" value={reg.valores[m.id]} onChange={e => setReg({ ...reg, valores: { ...reg.valores, [m.id]: e.target.value } })} /></label>)}
          <label className="span2">Inspetor *<input value={reg.inspetor} onChange={e => setReg({ ...reg, inspetor: e.target.value })} /></label>
          <label className="span2">Evidência<input value={reg.evidencia} onChange={e => setReg({ ...reg, evidencia: e.target.value })} /></label>
          <label className="span4">Observação<input value={reg.observacao} onChange={e => setReg({ ...reg, observacao: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setReg(null)}>Cancelar</button><button className="primario" onClick={() => acao('registrar', { inspetor: reg.inspetor, evidencia: reg.evidencia || null, observacao: reg.observacao || null,
          valores: Object.entries(reg.valores).filter(([, v]) => v !== '').map(([id, v]) => ({ medicao_id: Number(id), valor: Number(v) })) }, () => setReg(null))}>Registrar</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Inspeção ${form.numero}` : 'Nova inspeção em processo'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">OP *<Sel itens={apoio.ordens.filter(o => ['LIBERADA', 'EM_PROCESSO'].includes(o.status))} value={form.ordem_id} rotulo={apoio.rotOrdem} onChange={v => setForm({ ...form, ordem_id: v, operacao_id: '' })} /></label>
          <label className="span2">Etapa *<Sel itens={op?.operacoes ?? []} value={form.operacao_id} rotulo={o => `${o.sequencia} - ${o.descricao}${o.inspecao ? ' (ponto de controle)' : ''}`} onChange={v => setForm({ ...form, operacao_id: v })} /></label>
          <label className="span2">Ponto de controle *<input value={form.ponto_controle} onChange={e => setForm({ ...form, ponto_controle: e.target.value })} /></label>
          <label>Amostra<input type="number" min={1} value={form.amostra} onChange={e => setForm({ ...form, amostra: e.target.value })} /></label>
          <label>Inspetor<input value={form.inspetor} onChange={e => setForm({ ...form, inspetor: e.target.value })} /></label>
          <label className="span2">Parâmetro medido<input value={form.parametro_medido} onChange={e => setForm({ ...form, parametro_medido: e.target.value })} /></label>
          <label className="span2">Limite de especificação<input value={form.limite_especificacao} onChange={e => setForm({ ...form, limite_especificacao: e.target.value })} /></label>
        </div>
        <Grade cad={cad} linhas={form.medicoes} setLinhas={l => setForm({ ...form, medicoes: l })} nova={{ caracteristica: '', valor: '', limite_inferior: '', limite_superior: '' }}
          colunas={[{ campo: 'caracteristica', rotulo: 'Característica' }, { campo: 'limite_inferior', rotulo: 'Limite inferior', tipo: 'numero' }, { campo: 'limite_superior', rotulo: 'Limite superior', tipo: 'numero' }, { campo: 'valor', rotulo: 'Valor (opcional)', tipo: 'numero' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0254 Produto acabado e entrada no estoque ----------------------------------------------------------

export function EntradasProducao() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ ordem_id: '', status: '' })
  const { lista, carregar, erro, setErro } = useLista(`/producao/entradas?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const op = useOrdem(form?.ordem_id ?? '')
  const abrir = (id: number) => api(`/producao/entradas/${id}`).then(setSel).catch(e => setErro(e.message))
  const salvar = () => tentar(() => api('/producao/entradas', { body: { ordem_id: n(form.ordem_id), quantidade: Number(form.quantidade), lote: form.lote || null, data_producao: form.data_producao || null, data_validade: form.data_validade || null, local_id: n(form.local_id), observacao: form.observacao || null } }),
    setErro, r => { setForm(null); setSel(r); carregar(); apoio.carregarOrdens() })
  return (
    <>
      <div className="topo"><h1>Produto acabado e entrada no estoque</h1>{pode('PRD_ENTRADAS', 'incluir') && <button className="primario" onClick={() => setForm({ ordem_id: filtro.ordem_id, quantidade: '', lote: '', data_producao: hoje(), data_validade: '', local_id: '', observacao: '' })}>Nova entrada</button>}</div>
      <div className="filtros"><label>OP<Sel itens={apoio.ordens} value={filtro.ordem_id} vazio="Todas" rotulo={apoio.rotOrdem} onChange={v => setFiltro({ ...filtro, ordem_id: v })} /></label>
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ATIVA', 'ESTORNADA']} /></div>
      <p className="muted">Entra no estoque o apontado na última operação e ainda não entregue, pelo custo padrão da OP (D acabados / C elaboração). Produto com lote ou validade exige o dado; a OP conclui quando a quantidade total entra.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>OP</th><th>Produto</th><th className="num">Quantidade</th><th>Lote</th><th>Produção</th><th>Validade</th><th>Local</th><th className="num">Custo unitário</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.numero}</td><td>{e.ordem_numero}</td><td>{e.produto}</td><td className="num">{num(e.quantidade, 2)}</td><td>{e.lote}</td><td>{dataBR(e.data_producao)}</td><td>{dataBR(e.data_validade)}</td><td>{e.local}</td><td className="num">{num(e.custo_unitario, 4)}</td><td className="num">{brl(e.valor)}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma entrada.</div>}</div>
      {sel && <>
        <h2>Entrada {sel.numero} · OP {sel.ordem_numero}{sel.motivo_estorno && ` · ${sel.motivo_estorno}`}</h2>
        {sel.status === 'ATIVA' && pode('PRD_ENTRADAS', 'estornar') && <div className="botoes"><button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) tentar(() => api(`/producao/entradas/${sel.id}/estornar`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Estornar</button></div>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal titulo="Entrada de produto acabado" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">OP *<Sel itens={apoio.ordens.filter(o => ['LIBERADA', 'EM_PROCESSO'].includes(o.status))} value={form.ordem_id} rotulo={apoio.rotOrdem} onChange={v => setForm({ ...form, ordem_id: v })} /></label>
          <label>Quantidade *<input type="number" step="any" placeholder={op ? `saldo ${num(Number(op.quantidade_apontada) - Number(op.quantidade_produzida), 2)}` : ''} value={form.quantidade} onChange={e => setForm({ ...form, quantidade: e.target.value })} /></label>
          <label>Lote<input value={form.lote} onChange={e => setForm({ ...form, lote: e.target.value })} /></label>
          <label>Data de produção<input type="date" value={form.data_producao} onChange={e => setForm({ ...form, data_producao: e.target.value })} /></label>
          <label>Validade<input type="date" value={form.data_validade} onChange={e => setForm({ ...form, data_validade: e.target.value })} /></label>
          <label className="span2">Depósito<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} vazio="(destino da OP)" onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label className="span4">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Registrar entrada</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0255 Custeio industrial ------------------------------------------------------------------------------

export function CusteioIndustrial() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [ordem, setOrdem] = useState('')
  const [custeio, setCusteio] = useState<any>(null)
  const padroes = useLista('/producao/custos-padrao')
  const adicionais = useLista(`/producao/custos${ordem ? `?ordem_id=${ordem}` : ''}`)
  const [form, setForm] = useState<any>(null)
  const [rateio, setRateio] = useState<any>(null)
  const [calc, setCalc] = useState<any>(null)
  const erro = padroes.erro || adicionais.erro
  const setErro = (m: string) => { padroes.setErro(m); adicionais.setErro('') }
  useEffect(() => { if (ordem) api(`/producao/ordens/${ordem}/custeio`).then(setCusteio).catch(e => setErro(e.message)); else setCusteio(null) }, [ordem])
  const recarregar = () => { padroes.carregar(); adicionais.carregar(); if (ordem) api(`/producao/ordens/${ordem}/custeio`).then(setCusteio).catch(() => undefined) }
  const comCusto = apoio.ordens.filter(o => ['LIBERADA', 'EM_PROCESSO', 'CONCLUIDA'].includes(o.status))
  return (
    <>
      <div className="topo"><h1>Custeio industrial</h1>
        {pode('PRD_CUSTEIO', 'incluir') && <><button onClick={() => setCalc({ produto_id: '', local_id: cad.locais[0]?.id ?? '', observacao: '' })}>Calcular custo padrão</button>
          <button onClick={() => setRateio({ natureza: 'ENERGIA', base_rateio: 'HORAS', valor: '', data: hoje(), historico: '', ordens: [] })}>Ratear custo</button>
          <button className="primario" onClick={() => setForm({ ordem_id: ordem, natureza: 'ENERGIA', valor: '', data: hoje(), historico: '' })}>Custo adicional</button></>}</div>
      <p className="muted">Custo real da OP = materiais baixados + mão de obra e indiretos apontados + custos adicionais (diretos ou rateados por horas/quantidade) + retrabalho; o padrão absorvido é o valor das entradas. A diferença vira variação no encerramento. O custo padrão é o roll-up da ficha e do roteiro, aprovado como vigente.</p>
      {erro && !form && !rateio && !calc && <div className="erro">{erro}</div>}
      <div className="filtros"><label>OP<Sel itens={apoio.ordens} value={ordem} vazio="(escolha para ver o custeio)" rotulo={apoio.rotOrdem} onChange={setOrdem} /></label></div>
      {custeio && <>
        <div className="cards">
          {[['Materiais', custeio.custo_materiais], ['Mão de obra', custeio.custo_mao_de_obra], ['Indiretos', custeio.custos_indiretos], ['Custo real', custeio.custo_total], ['Padrão da OP', custeio.padrao_total], ['Padrão absorvido', custeio.padrao_absorvido]].map(([r, v]) =>
            <div key={r as string} className="card kpi"><div className="rotulo">{r}</div><div className="valor">{brl(v as number)}</div></div>)}
          <div className={`card kpi${custeio.variacao > 0 ? ' alerta' : ''}`}><div className="rotulo">Variação (real − absorvido)</div><div className="valor">{brl(custeio.variacao)}</div></div>
          <div className="card kpi"><div className="rotulo">Custo unitário real</div><div className="valor">{custeio.custo_unitario === null ? '—' : num(custeio.custo_unitario, 4)}</div></div>
          <div className="card kpi"><div className="rotulo">Horas aplicadas</div><div className="valor">{num(custeio.horas_aplicadas, 2)}</div></div>
          <div className="card kpi"><div className="rotulo">Refugo</div><div className="valor">{num(custeio.quantidade_refugo, 2)} ({num(custeio.refugo_percentual, 1)}%)</div></div>
          <div className="card kpi"><div className="rotulo">Desvio do padrão</div><div className="valor">{custeio.desvio_percentual === null ? '—' : `${num(custeio.desvio_percentual, 1)}%`}</div></div>
        </div>
        <h2>Componentes de custo</h2>
        <div className="tabela"><table><thead><tr><th>Natureza</th><th>Base de rateio</th><th className="num">Valor</th></tr></thead>
          <tbody>{custeio.componentes_custo.map((c: any) => <tr key={c.natureza}><td>{c.natureza.replace(/_/g, ' ')}</td><td>{c.base_rateio}</td><td className="num">{brl(c.valor)}</td></tr>)}</tbody></table></div>
        <div className="tabela"><table><thead><tr><th>Material</th><th className="num">Previsto</th><th className="num">Consumido</th><th className="num">Desvio qtd</th><th className="num">Custo padrão</th><th className="num">Custo real</th><th className="num">Desvio</th></tr></thead>
          <tbody>{custeio.componentes.map((c: any) => <tr key={c.componente_id} className={c.desvio_valor > 0 ? 'alerta' : ''}><td>{c.produto}</td><td className="num">{num(c.quantidade_prevista, 4)}</td><td className="num">{num(c.quantidade_consumida, 4)}</td><td className="num">{num(c.desvio_quantidade, 4)}</td><td className="num">{brl(c.custo_padrao)}</td><td className="num">{brl(c.custo_real)}</td><td className="num">{brl(c.desvio_valor)}</td></tr>)}</tbody></table></div>
      </>}
      <h2>Custos adicionais</h2>
      <div className="tabela"><table><thead><tr><th>OP</th><th>Natureza</th><th>Base</th><th>Rateio</th><th>Data</th><th>Histórico</th><th className="num">Valor</th><th>Situação</th><th /></tr></thead>
        <tbody>{adicionais.lista.map(c => <tr key={c.id}><td>{c.ordem_numero}</td><td>{c.natureza}</td><td>{c.base_rateio}</td><td>{c.lote_rateio}</td><td>{dataBR(c.data)}</td><td>{c.historico}</td><td className="num">{brl(c.valor)}</td><td><Situacao s={c.status} /></td>
          <td>{c.status === 'ATIVO' && pode('PRD_CUSTEIO', 'estornar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) tentar(() => api(`/producao/custos/${c.id}/estornar`, { body: { motivo: m } }), setErro, recarregar) }}>Estornar</button>}</td></tr>)}</tbody></table>
        {adicionais.lista.length === 0 && <div className="vazio">Nenhum custo adicional.</div>}</div>
      <h2>Custo padrão</h2>
      <div className="tabela"><table><thead><tr><th>Produto</th><th>Cálculo</th><th className="num">Material</th><th className="num">MO</th><th className="num">Indireto</th><th className="num">Unitário</th><th className="num">Horas/un</th><th>Aprovado por</th><th>Situação</th><th /></tr></thead>
        <tbody>{padroes.lista.map(c => <tr key={c.id}><td>{c.produto}</td><td>{dataBR(c.data_calculo)}</td><td className="num">{num(c.custo_material, 4)}</td><td className="num">{num(c.custo_mao_obra, 4)}</td><td className="num">{num(c.custo_indireto, 4)}</td><td className="num">{num(c.custo_unitario, 4)}</td><td className="num">{num(c.horas_unitarias, 6)}</td><td>{c.aprovado_por_nome}</td><td><Situacao s={c.status} /></td>
          <td>{c.status === 'RASCUNHO' && pode('PRD_CUSTEIO', 'aprovar') && <button className="pequeno" onClick={async () => (await confirmar('Aprovar este custo padrão (substitui o vigente)?')) && tentar(() => api(`/producao/custos-padrao/${c.id}/aprovar`, { body: {} }), setErro, recarregar)}>Aprovar</button>}</td></tr>)}</tbody></table>
        {padroes.lista.length === 0 && <div className="vazio">Nenhum custo padrão calculado.</div>}</div>
      {calc && <Modal estreito titulo="Calcular custo padrão (roll-up)" onFechar={() => setCalc(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Produto *<Sel itens={cad.produtos} value={calc.produto_id} rotulo={cad.rotProduto} onChange={v => setCalc({ ...calc, produto_id: v })} /></label>
          <label className="span4">Custo médio dos componentes no local<Sel itens={cad.locais} value={calc.local_id} rotulo={cad.rotLocal} vazio="(último custo do cadastro)" onChange={v => setCalc({ ...calc, local_id: v })} /></label>
          <label className="span4">Observação<input value={calc.observacao} onChange={e => setCalc({ ...calc, observacao: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setCalc(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api('/producao/custos-padrao', { body: { produto_id: n(calc.produto_id), local_id: n(calc.local_id), observacao: calc.observacao || null } }), setErro, () => { setCalc(null); recarregar() })}>Calcular</button></div>
      </Modal>}
      {form && <Modal estreito titulo="Custo adicional direto" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">OP *<Sel itens={comCusto} value={form.ordem_id} rotulo={apoio.rotOrdem} onChange={v => setForm({ ...form, ordem_id: v })} /></label>
          <label className="span2">Natureza<Opcoes valor={form.natureza} onChange={v => setForm({ ...form, natureza: v })} opcoes={NATUREZAS} /></label>
          <label>Valor *<input type="number" step="0.01" value={form.valor} onChange={e => setForm({ ...form, valor: e.target.value })} /></label>
          <label>Data<input type="date" value={form.data} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
          <label className="span4">Contrapartida<Sel itens={cad.contas} value={form.conta_credito_id} rotulo={cad.rotConta} vazio="(não contabiliza)" onChange={v => setForm({ ...form, conta_credito_id: v })} /></label>
          <label className="span4">Histórico<input value={form.historico} onChange={e => setForm({ ...form, historico: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api('/producao/custos', { body: { ordem_id: n(form.ordem_id), natureza: form.natureza, valor: Number(form.valor), data: form.data || null, conta_credito_id: n(form.conta_credito_id), historico: form.historico || null } }), setErro, () => { setForm(null); recarregar() })}>Lançar</button></div>
      </Modal>}
      {rateio && <Modal titulo="Rateio de custo entre OPs" onFechar={() => setRateio(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label>Natureza<Opcoes valor={rateio.natureza} onChange={v => setRateio({ ...rateio, natureza: v })} opcoes={NATUREZAS} /></label>
          <label>Base<Opcoes valor={rateio.base_rateio} onChange={v => setRateio({ ...rateio, base_rateio: v })} opcoes={['HORAS', 'QUANTIDADE']} /></label>
          <label>Valor *<input type="number" step="0.01" value={rateio.valor} onChange={e => setRateio({ ...rateio, valor: e.target.value })} /></label>
          <label>Data<input type="date" value={rateio.data} onChange={e => setRateio({ ...rateio, data: e.target.value })} /></label>
          <label className="span4">Contrapartida<Sel itens={cad.contas} value={rateio.conta_credito_id} rotulo={cad.rotConta} vazio="(não contabiliza)" onChange={v => setRateio({ ...rateio, conta_credito_id: v })} /></label>
          <label className="span4">Histórico<input value={rateio.historico} onChange={e => setRateio({ ...rateio, historico: e.target.value })} /></label>
          <label className="span4">OPs<select multiple size={8} value={rateio.ordens.map(String)} onChange={e => setRateio({ ...rateio, ordens: Array.from(e.target.selectedOptions).map(o => o.value) })}>{comCusto.map(o => <option key={o.id} value={o.id}>{apoio.rotOrdem(o)}</option>)}</select></label>
        </div>
        <div className="botoes"><button onClick={() => setRateio(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api('/producao/custos/rateio', { body: { natureza: rateio.natureza, base_rateio: rateio.base_rateio, valor: Number(rateio.valor), data: rateio.data || null, conta_credito_id: n(rateio.conta_credito_id), historico: rateio.historico || null, ordens: rateio.ordens.map(Number) } }), setErro, () => { setRateio(null); recarregar() })}>Ratear</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0256 Reprocessamento e retrabalho --------------------------------------------------------------------

export function RetrabalhosProducao() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/producao/retrabalhos${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [etapas, setEtapas] = useState<any>(null)
  const [conclusao, setConclusao] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/producao/retrabalhos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any, depois?: () => void) => tentar(() => api(`/producao/retrabalhos/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/producao/retrabalhos/${form.id}` : '/producao/retrabalhos', { method: form.id ? 'PUT' : 'POST', body: {
    ordem_origem_id: n(form.ordem_origem_id), lote_afetado: form.lote_afetado || null, local_id: n(form.local_id), quantidade: Number(form.quantidade), motivo_retrabalho: form.motivo_retrabalho, plano_correcao: form.plano_correcao,
    custo_extra_estimado: Number(form.custo_extra_estimado || 0), exige_inspecao_final: form.exige_inspecao_final, aprovador_id: n(form.aprovador_id),
    etapas: form.etapas.map((e: any) => ({ sequencia: Number(e.sequencia), etapa: e.etapa, data_prevista: e.data_prevista || null, equipe: e.equipe, centro_trabalho_id: n(e.centro_trabalho_id), horas_previstas: Number(e.horas_previstas || 0) })) } }),
    setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Reprocessamento e retrabalho</h1>{pode('PRD_RETRABALHO', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ ordem_origem_id: '', lote_afetado: '', local_id: '', quantidade: '', motivo_retrabalho: '', plano_correcao: '', custo_extra_estimado: 0, exige_inspecao_final: true, aprovador_id: '', etapas: [{ sequencia: 1, etapa: '', data_prevista: '', equipe: '', centro_trabalho_id: '', horas_previstas: '' }] }) }}>Novo retrabalho</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['SOLICITADO', 'APROVADO', 'EM_EXECUCAO', 'CONCLUIDO', 'REPROVADO', 'CANCELADO']} /></div>
      <p className="muted">Retrabalho do produzido pela OP, aprovado pelo aprovador designado (outro usuário). As etapas apontam horas pelo custo do centro; na conclusão, recuperado + sucata = quantidade, a sucata sai do estoque e, com inspeção final reprovada, nada é recuperado. Com a OP aberta o custo entra no custeio dela.</p>
      {erro && !form && !etapas && !conclusao && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>OP origem</th><th>Produto</th><th>Lote</th><th className="num">Quantidade</th><th>Motivo</th><th>Aprovador</th><th className="num">Estimado</th><th className="num">Real</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}`} onClick={() => abrir(r.id)}><td>{r.numero}</td><td>{r.ordem_numero}</td><td>{r.produto}</td><td>{r.lote_afetado}</td><td className="num">{num(r.quantidade, 2)}</td><td>{r.motivo_retrabalho}</td><td>{r.aprovador}</td><td className="num">{brl(r.custo_extra_estimado)}</td><td className="num">{brl(r.custo_real)}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum retrabalho.</div>}</div>
      {sel && <>
        <h2>Retrabalho {sel.numero} · OP {sel.ordem_numero}{sel.motivo_decisao && ` · ${sel.motivo_decisao}`}{sel.status === 'CONCLUIDO' && ` · recuperado ${num(sel.quantidade_recuperada, 2)}, sucata ${num(sel.quantidade_sucata, 2)} (${brl(sel.valor_sucata)})`}</h2>
        <div className="botoes">
          {sel.status === 'SOLICITADO' && pode('PRD_RETRABALHO', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, lote_afetado: sel.lote_afetado ?? '', etapas: sel.etapas.map((e: any) => ({ sequencia: e.sequencia, etapa: e.etapa, data_prevista: e.data_prevista ?? '', equipe: e.equipe, centro_trabalho_id: e.centro_trabalho_id ?? '', horas_previstas: e.horas_previstas })) }) }}>Alterar</button>}
          {sel.status === 'SOLICITADO' && pode('PRD_RETRABALHO', 'aprovar') && <><button className="primario" onClick={() => acao('decidir', { aprovar: true })}>Aprovar</button>
            <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da reprovação:'); if (m) acao('decidir', { aprovar: false, motivo: m }) }}>Reprovar</button></>}
          {['APROVADO', 'EM_EXECUCAO'].includes(sel.status) && pode('PRD_RETRABALHO', 'executar') && <button onClick={() => setEtapas(Object.fromEntries(sel.etapas.map((e: any) => [e.id, { horas_realizadas: e.horas_realizadas, resultado: e.resultado ?? '' }])))}>Registrar etapas</button>}
          {sel.status === 'EM_EXECUCAO' && pode('PRD_RETRABALHO', 'executar') && <button className="primario" onClick={() => setConclusao({ resultado_inspecao: sel.exige_inspecao_final ? 'APROVADO' : '', quantidade_recuperada: sel.quantidade, quantidade_sucata: 0 })}>Concluir</button>}
          {['SOLICITADO', 'APROVADO'].includes(sel.status) && pode('PRD_RETRABALHO', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">Plano de correção: {sel.plano_correcao}{sel.exige_inspecao_final && ` · inspeção final ${sel.resultado_inspecao ?? 'pendente'}`}</p>
        <div className="tabela"><table><thead><tr><th>Seq.</th><th>Etapa</th><th>Equipe</th><th>Centro</th><th>Prevista</th><th className="num">Horas previstas</th><th className="num">Realizadas</th><th>Resultado</th></tr></thead>
          <tbody>{sel.etapas.map((e: any) => <tr key={e.id}><td>{e.sequencia}</td><td>{e.etapa}</td><td>{e.equipe}</td><td>{e.centro_trabalho}</td><td>{dataBR(e.data_prevista)}</td><td className="num">{num(e.horas_previstas, 2)}</td><td className="num">{num(e.horas_realizadas, 2)}</td><td>{e.resultado}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {etapas && <Modal titulo={`Etapas do retrabalho ${sel.numero}`} onFechar={() => setEtapas(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="tabela"><table><thead><tr><th>Etapa</th><th>Horas realizadas</th><th>Resultado</th></tr></thead>
          <tbody>{sel.etapas.map((e: any) => <tr key={e.id}><td>{e.sequencia} - {e.etapa}</td><td><input type="number" step="any" style={{ width: 90 }} value={etapas[e.id].horas_realizadas} onChange={ev => setEtapas({ ...etapas, [e.id]: { ...etapas[e.id], horas_realizadas: ev.target.value } })} /></td>
            <td><input value={etapas[e.id].resultado} onChange={ev => setEtapas({ ...etapas, [e.id]: { ...etapas[e.id], resultado: ev.target.value } })} /></td></tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setEtapas(null)}>Cancelar</button><button className="primario" onClick={() => acao('etapas', { etapas: Object.entries(etapas).filter(([, v]: any) => (v.resultado || '').trim()).map(([id, v]: any) => ({ etapa_id: Number(id), horas_realizadas: Number(v.horas_realizadas || 0), resultado: v.resultado })) }, () => setEtapas(null))}>Registrar</button></div>
      </Modal>}
      {conclusao && <Modal estreito titulo={`Concluir retrabalho ${sel.numero}`} onFechar={() => setConclusao(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          {sel.exige_inspecao_final && <label className="span4">Inspeção final<Opcoes valor={conclusao.resultado_inspecao} onChange={v => setConclusao({ ...conclusao, resultado_inspecao: v })} opcoes={['APROVADO', 'REPROVADO']} /></label>}
          <label className="span2">Recuperado<input type="number" step="any" value={conclusao.quantidade_recuperada} onChange={e => setConclusao({ ...conclusao, quantidade_recuperada: e.target.value })} /></label>
          <label className="span2">Sucata<input type="number" step="any" value={conclusao.quantidade_sucata} onChange={e => setConclusao({ ...conclusao, quantidade_sucata: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setConclusao(null)}>Cancelar</button><button className="primario" onClick={() => acao('concluir', { resultado_inspecao: conclusao.resultado_inspecao || null, quantidade_recuperada: Number(conclusao.quantidade_recuperada || 0), quantidade_sucata: Number(conclusao.quantidade_sucata || 0) }, () => setConclusao(null))}>Concluir</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Retrabalho ${form.numero}` : 'Novo retrabalho'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['proc', 'Processo e aprovação'], ['et', 'Etapas retrabalho']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">OP de origem *<Sel itens={apoio.ordens.filter(o => Number(o.quantidade_produzida) > 0)} value={form.ordem_origem_id} rotulo={apoio.rotOrdem} onChange={v => setForm({ ...form, ordem_origem_id: v })} /></label>
          <label>Lote afetado<input value={form.lote_afetado} onChange={e => setForm({ ...form, lote_afetado: e.target.value })} /></label>
          <label>Quantidade *<input type="number" step="any" value={form.quantidade} onChange={e => setForm({ ...form, quantidade: e.target.value })} /></label>
          <label className="span2">Local do lote<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} vazio="(destino da OP)" onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Custo extra estimado<input type="number" step="0.01" value={form.custo_extra_estimado} onChange={e => setForm({ ...form, custo_extra_estimado: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.exige_inspecao_final} onChange={e => setForm({ ...form, exige_inspecao_final: e.target.checked })} /> Exige inspeção final</label>
          <label className="span4">Plano de correção *<textarea rows={3} value={form.plano_correcao} onChange={e => setForm({ ...form, plano_correcao: e.target.value })} /></label>
        </div>}
        {aba === 'proc' && <div className="form">
          <label className="span4">Motivo do retrabalho *<input value={form.motivo_retrabalho} onChange={e => setForm({ ...form, motivo_retrabalho: e.target.value })} /></label>
          <label className="span2">Aprovador *<Sel itens={cad.usuarios} value={form.aprovador_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, aprovador_id: v })} /></label>
        </div>}
        {aba === 'et' && <Grade cad={cad} linhas={form.etapas} setLinhas={l => setForm({ ...form, etapas: l })} nova={{ sequencia: form.etapas.length + 1, etapa: '', data_prevista: '', equipe: '', centro_trabalho_id: '', horas_previstas: '' }}
          colunas={[{ campo: 'sequencia', rotulo: 'Seq.', tipo: 'numero' }, { campo: 'etapa', rotulo: 'Etapa' }, { campo: 'equipe', rotulo: 'Equipe' }, { campo: 'centro_trabalho_id', rotulo: 'Centro', itens: apoio.centros, rotulo_item: apoio.rotCentro }, { campo: 'data_prevista', rotulo: 'Data prevista', tipo: 'data' }, { campo: 'horas_previstas', rotulo: 'Horas previstas', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0257 Encerramento da OP -----------------------------------------------------------------------------

export function EncerramentoOrdens() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/producao/encerramentos${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [previa, setPrevia] = useState<any>(null)
  const abrir = (id: number) => api(`/producao/encerramentos/${id}`).then(setSel).catch(e => setErro(e.message))
  const verPrevia = (id: string) => { if (id) api(`/producao/ordens/${id}/encerramento`).then(setPrevia).catch(e => setErro(e.message)); else setPrevia(null) }
  const salvar = () => tentar(() => api('/producao/encerramentos', { body: { ordem_id: n(form.ordem_id), data_fechamento: form.data_fechamento || null, aprovacao_producao: form.aprovacao_producao, observacao: form.observacao || null, pendencias: form.pendencias.map((p: any) => ({ tipo: p.tipo, descricao: p.descricao, responsavel: p.responsavel })) } }),
    setErro, r => { setForm(null); setPrevia(null); setSel(r); carregar(); apoio.carregarOrdens() })
  return (
    <>
      <div className="topo"><h1>Encerramento da ordem de produção</h1>{pode('PRD_ENCERRAMENTO', 'encerrar') && <button className="primario" onClick={() => { setPrevia(null); setForm({ ordem_id: '', data_fechamento: hoje(), aprovacao_producao: '', observacao: '', pendencias: [] }) }}>Encerrar OP</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['ENCERRADO', 'ESTORNADO']} /></div>
      <p className="muted">Fecha a OP com o custo real × padrão absorvido e lança a variação (D variação / C elaboração quando desfavorável). Impedem: apontado sem entrada, requisição aberta, inspeção pendente, parada aberta e retrabalho em aberto. Saldo aberto exige a pendência SALDO_ABERTO com o responsável; a reserva restante é liberada.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>OP</th><th>Fechamento</th><th className="num">Planejado</th><th className="num">Produzido</th><th className="num">Saldo aberto</th><th className="num">Custo real</th><th className="num">Padrão absorvido</th><th className="num">Variação</th><th>Aprovação</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.ordem_numero}</td><td>{dataBR(e.data_fechamento)}</td><td className="num">{num(e.quantidade_planejada, 2)}</td><td className="num">{num(e.quantidade_produzida, 2)}</td><td className="num">{num(e.saldo_aberto, 2)}</td><td className="num">{brl(e.custo_final)}</td><td className="num">{brl(e.custo_padrao_absorvido)}</td><td className="num">{brl(e.variacao)}</td><td>{e.aprovacao_producao}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum encerramento.</div>}</div>
      {sel && <>
        <h2>Encerramento · OP {sel.ordem_numero}{sel.lotes_gerados && ` · lotes ${sel.lotes_gerados}`}{sel.diferencas && ` · ${sel.diferencas}`}{sel.motivo_reabertura && ` · reaberta: ${sel.motivo_reabertura}`}</h2>
        {sel.status === 'ENCERRADO' && pode('PRD_ENCERRAMENTO', 'reabrir') && <div className="botoes"><button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da reabertura (estorna a variação):'); if (m) tentar(() => api(`/producao/encerramentos/${sel.id}/reabrir`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Reabrir OP</button></div>}
        <p className="muted">Material {brl(sel.custo_material)} · MO {brl(sel.custo_mao_obra)} · indiretos {brl(sel.custo_indireto)} · aprovado por {sel.aprovado_por_nome}{sel.lancamento_id && ` · lançamento ${sel.lancamento_id}`}</p>
        <div className="tabela"><table><thead><tr><th>Tipo</th><th>Descrição</th><th>Responsável</th><th>Automática</th></tr></thead>
          <tbody>{sel.pendencias.map((p: any) => <tr key={p.id}><td>{p.tipo}</td><td>{p.descricao}</td><td>{p.responsavel}</td><td>{p.automatica ? 'sim' : ''}</td></tr>)}</tbody></table>
          {sel.pendencias.length === 0 && <div className="vazio">Sem pendências.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo="Encerrar ordem de produção" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">OP *<Sel itens={apoio.ordens.filter(o => ['LIBERADA', 'EM_PROCESSO', 'CONCLUIDA'].includes(o.status))} value={form.ordem_id} rotulo={apoio.rotOrdem} onChange={v => { setForm({ ...form, ordem_id: v }); verPrevia(v) }} /></label>
          <label>Data de fechamento<input type="date" value={form.data_fechamento} onChange={e => setForm({ ...form, data_fechamento: e.target.value })} /></label>
          <label>Aprovação da produção *<input value={form.aprovacao_producao} onChange={e => setForm({ ...form, aprovacao_producao: e.target.value })} /></label>
          <label className="span4">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>
        {previa && <>
          <p className={previa.pendencias_bloqueantes.length ? 'aviso' : 'muted'}>Planejado {num(previa.quantidade_planejada, 2)} · produzido {num(previa.quantidade_produzida, 2)} · saldo aberto {num(previa.saldo_aberto, 2)} · real {brl(previa.custo_final)} · absorvido {brl(previa.custo_padrao_absorvido)} · variação {brl(previa.variacao)}
            {previa.pendencias_bloqueantes.length > 0 && ` · impedem: ${previa.pendencias_bloqueantes.map((p: any) => p.descricao).join('; ')}`}</p>
        </>}
        <h2>Pendências</h2>
        <Grade cad={cad} linhas={form.pendencias} setLinhas={l => setForm({ ...form, pendencias: l })} nova={{ tipo: previa && Number(previa.saldo_aberto) > 0 ? 'SALDO_ABERTO' : 'OUTRA', descricao: '', responsavel: '' }}
          colunas={[{ campo: 'tipo', rotulo: 'Tipo', opcoes: ['SALDO_ABERTO', 'RESERVA', 'APONTADO_SEM_ENTRADA', 'DOCUMENTO', 'OUTRA'] }, { campo: 'descricao', rotulo: 'Descrição' }, { campo: 'responsavel', rotulo: 'Responsável' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={async () => (await confirmar('Encerrar a OP e lançar a variação?')) && salvar()}>Encerrar</button></div>
      </Modal>}
    </>
  )
}
