// Projetos e obras (claude-2) — Atlas ERP-0232 a ERP-0243
import { useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Eventos, Grade, Sel, Situacao, n, pedirMotivo, tentar, useCad, useLista } from './estoque_wms'
import { avisar, confirmar, pedirTexto } from '../components/Dialogo'

const TIPOS_PROJETO = ['OBRA', 'IMPLANTACAO', 'SERVICO', 'INTERNO', 'PD']
const PRIORIDADES = ['BAIXA', 'MEDIA', 'ALTA', 'CRITICA']
const CAT_DESPESA = ['MATERIAL', 'SERVICO', 'VIAGEM', 'EQUIPAMENTO', 'TERCEIROS', 'OUTROS']
const CAT_RISCO = ['TECNICO', 'PRAZO', 'CUSTO', 'FORNECEDOR', 'SEGURANCA', 'AMBIENTAL', 'LEGAL', 'CLIENTE']

const qs = (f: Record<string, string>) => new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString()
const rotProjeto = (p: any) => `${p.codigo} - ${p.nome}`
const rotAtv = (a: any) => `${a.codigo} - ${a.entregavel}`
const rotFunc = (f: any) => `${f.matricula} - ${f.nome}`

function Opcoes({ valor, onChange, opcoes }: { valor: string; onChange: (v: string) => void; opcoes: string[] }) {
  return <select value={valor} onChange={e => onChange(e.target.value)}>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select>
}

function Lista({ rotulo, valor, onChange, opcoes, vazio = 'Todas' }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: string[]; vazio?: string }) {
  return <label>{rotulo}<select value={valor} onChange={e => onChange(e.target.value)}><option value="">{vazio}</option>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select></label>
}

/** Apoio comum: projetos da filial, atividades do projeto escolhido, colaboradores e centros de custo. */
function useApoio(projetoId?: string) {
  const [projetos, setProjetos] = useState<any[]>([])
  const [funcionarios, setFuncionarios] = useState<any[]>([])
  const [centros, setCentros] = useState<any[]>([])
  const [atividades, setAtividades] = useState<any[]>([])
  useEffect(() => {
    api('/projetos/projetos').then(setProjetos).catch(() => undefined)
    api('/folha/funcionarios').then(setFuncionarios).catch(() => undefined)
    api('/contabil/centros-custo').then(setCentros).catch(() => undefined)
  }, [])
  useEffect(() => { if (projetoId) api(`/projetos/atividades?projeto_id=${projetoId}`).then(setAtividades).catch(() => undefined); else setAtividades([]) }, [projetoId])
  return { projetos, funcionarios, centros, atividades }
}

function FiltroProjeto({ projetos, valor, onChange }: { projetos: any[]; valor: string; onChange: (v: string) => void }) {
  return <label>Projeto<Sel itens={projetos} value={valor} vazio="Todos" rotulo={rotProjeto} onChange={onChange} /></label>
}

// ---- ERP-0232 Portfólio --------------------------------------------------------------------------

export function PortfolioProjetos() {
  const [filtro, setFiltro] = useState({ ano: '', status: '' })
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/projetos/portfolio?${qs(filtro)}`).then(setD).catch(e => setErro(e.message)) }, [filtro])
  const kpi = (r: string, v: any, alerta = false) => <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{v}</div></div>
  return (
    <>
      <div className="topo"><h1>Portfólio de projetos</h1></div>
      <div className="filtros"><label>Ano de planejamento<input type="number" placeholder="todos" value={filtro.ano} onChange={e => setFiltro({ ...filtro, ano: e.target.value })} /></label>
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['PLANEJAMENTO', 'EM_ANDAMENTO', 'SUSPENSO', 'ENCERRADO', 'CANCELADO']} vazio="Todas" /></div>
      {erro && <div className="erro">{erro}</div>}
      {d && <>
        <div className="cards">
          {kpi('Projetos ativos', d.projetos_ativos)}{kpi('Orçamento total', brl(d.orcamento_total))}{kpi('Realizado', brl(d.realizado))}
          {kpi('Custo comprometido', brl(d.custo_comprometido))}{kpi('Desvio', brl(d.desvio), d.desvio > 0)}{kpi('Receita contratada', brl(d.receita_total))}
          {kpi('Faturado', brl(d.faturado))}{kpi('Margem projetada', brl(d.margem_projetada), d.margem_projetada < 0)}
          {kpi('Riscos altos', d.risco_alto, d.risco_alto > 0)}{kpi('Projetos atrasados', d.atrasados, d.atrasados > 0)}
        </div>
        <div className="tabela"><table><thead><tr><th>Código</th><th>Projeto</th><th>Tipo</th><th>Gerente</th><th>Prazo</th><th className="num">Orçamento</th><th className="num">Custo</th><th className="num">Comprometido</th><th className="num">Desvio</th><th className="num">Avanço</th><th className="num">Margem</th><th className="num">Riscos altos</th><th>Situação</th></tr></thead>
          <tbody>{d.projetos.map((p: any) => <tr key={p.id} className={p.atrasado ? 'alerta' : ''}><td>{p.codigo}</td><td>{p.nome}</td><td>{p.tipo_projeto}</td><td>{p.gerente}</td><td>{dataBR(p.prazo)}{p.atrasado && ' (atrasado)'}</td>
            <td className="num">{brl(p.orcamento)}</td><td className="num">{brl(p.custo)}</td><td className="num">{brl(p.comprometido)}</td><td className="num">{brl(p.desvio)}</td><td className="num">{num(p.avanco_fisico, 1)}%</td>
            <td className="num">{brl(p.margem_projetada)}{p.margem_percentual !== null && ` (${num(p.margem_percentual, 1)}%)`}</td><td className="num">{p.riscos_altos || ''}</td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
          {d.projetos.length === 0 && <div className="vazio">Nenhum projeto.</div>}</div>
      </>}
    </>
  )
}

// ---- ERP-0233 Cadastro do projeto -----------------------------------------------------------------------

export function CadastroProjetos() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ status: '', tipo_projeto: '', q: '' })
  const { lista, carregar, erro, setErro } = useLista(`/projetos/projetos?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [custos, setCustos] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [req, setReq] = useState<any>(null)
  const abrir = (id: number) => { api(`/projetos/projetos/${id}`).then(setSel).catch(e => setErro(e.message)); api(`/projetos/projetos/${id}/custos`).then(setCustos).catch(() => setCustos(null)) }
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/projetos/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { carregar(); abrir(r.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/projetos/${form.id}` : '/projetos/projetos', { method: form.id ? 'PUT' : 'POST', body: {
    ...form, cliente_id: n(form.cliente_id), gerente_id: n(form.gerente_id), centro_custo_id: n(form.centro_custo_id), local_estoque_id: n(form.local_estoque_id), contrato_id: n(form.contrato_id),
    orcamento: Number(form.orcamento), valor_contratado: Number(form.valor_contratado || 0), area_solicitante: form.area_solicitante || null, local_execucao: form.local_execucao || null, centro_resultado: form.centro_resultado || null,
    equipe: form.equipe.map((m: any) => ({ funcionario_id: n(m.funcionario_id), funcao: m.funcao, dedicacao_percentual: Number(m.dedicacao_percentual || 100), inicio: m.inicio, fim: m.fim || null })) } }),
    setErro, r => { setForm(null); carregar(); abrir(r.id) })
  const novo = () => ({ codigo: '', nome: '', tipo_projeto: 'OBRA', cliente_id: '', area_solicitante: '', patrocinador: '', gerente_id: '', objetivo: '', data_inicio: hoje(), fim_previsto: hoje(90), local_execucao: '', orcamento: '', valor_contratado: 0,
    prioridade: 'MEDIA', moeda: 'BRL', centro_custo_id: '', centro_resultado: '', contrato_id: '', local_estoque_id: '', equipe: [] })
  const editar = (p: any) => ({ ...novo(), ...Object.fromEntries(Object.keys(novo()).map(k => [k, p[k] ?? ''])), id: p.id, equipe: p.equipe.map((m: any) => ({ funcionario_id: m.funcionario_id, funcao: m.funcao, dedicacao_percentual: m.dedicacao_percentual, inicio: m.inicio, fim: m.fim ?? '' })) })
  return (
    <>
      <div className="topo"><h1>Cadastro do projeto</h1>{pode('PRJ_PROJETOS', 'incluir') && <button className="primario" onClick={() => { setForm(novo()) }}>Novo projeto</button>}</div>
      <div className="filtros"><input placeholder="Código ou nome…" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['PLANEJAMENTO', 'EM_ANDAMENTO', 'SUSPENSO', 'ENCERRADO', 'CANCELADO']} />
        <Lista rotulo="Tipo" valor={filtro.tipo_projeto} onChange={v => setFiltro({ ...filtro, tipo_projeto: v })} opcoes={TIPOS_PROJETO} vazio="Todos" /></div>
      <p className="muted">O projeto nasce em planejamento; para iniciar precisa de centro de custo e EAP dentro do orçamento. Depois de iniciado, orçamento e fim previsto só mudam por mudança de escopo aprovada.</p>
      {erro && !form && !req && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Nome</th><th>Tipo</th><th>Cliente / área</th><th>Gerente</th><th>Início</th><th>Fim previsto</th><th className="num">Orçamento</th><th>Prioridade</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${sel?.id === p.id ? ' selecionada' : ''}`} onClick={() => abrir(p.id)}><td>{p.codigo}</td><td>{p.nome}</td><td>{p.tipo_projeto}</td><td>{p.cliente ?? p.area_solicitante}</td><td>{p.gerente}</td><td>{dataBR(p.data_inicio)}</td><td>{dataBR(p.fim_previsto)}</td><td className="num">{brl(p.orcamento)}</td><td>{p.prioridade}</td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum projeto.</div>}</div>
      {sel && <>
        <h2>{sel.codigo} · {sel.nome}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {['PLANEJAMENTO', 'EM_ANDAMENTO', 'SUSPENSO'].includes(sel.status) && pode('PRJ_PROJETOS', 'alterar') && <button onClick={() => { setForm(editar(sel)) }}>Alterar</button>}
          {sel.status === 'PLANEJAMENTO' && pode('PRJ_PROJETOS', 'iniciar') && <button className="primario" onClick={async () => (await confirmar('Iniciar o projeto?')) && acao('iniciar')}>Iniciar</button>}
          {sel.status === 'EM_ANDAMENTO' && pode('PRJ_PROJETOS', 'suspender') && <button onClick={async () => { const m = await pedirMotivo('Motivo da suspensão:'); if (m) acao('suspender', { motivo: m }) }}>Suspender</button>}
          {sel.status === 'SUSPENSO' && pode('PRJ_PROJETOS', 'suspender') && <button className="primario" onClick={() => acao('retomar')}>Retomar</button>}
          {sel.status === 'EM_ANDAMENTO' && pode('PRJ_REQUISICOES', 'incluir') && <button onClick={() => setReq({ atividade_id: '', justificativa: '', data_necessidade: '', prioridade: 'MEDIA', tipo_necessidade: 'MATERIAL', enviar_aprovacao: false, itens: [{ produto_id: '', descricao: '', unidade: 'UN', quantidade: '', valor_estimado: '' }] })}>Requisitar compra</button>}
          {['PLANEJAMENTO', 'EM_ANDAMENTO', 'SUSPENSO'].includes(sel.status) && pode('PRJ_PROJETOS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.status === 'PLANEJAMENTO' && pode('PRJ_PROJETOS', 'excluir') && <button className="perigo" onClick={async () => (await confirmar('Excluir o projeto?')) && tentar(() => api(`/projetos/projetos/${sel.id}`, { method: 'DELETE' }), setErro, () => { setSel(null); carregar() })}>Excluir</button>}
        </div>
        <p className="muted">Patrocinador: {sel.patrocinador} · gerente {sel.gerente} · {sel.local_execucao ?? sel.area_solicitante} · CR {sel.centro_resultado ?? '—'}{sel.contrato && ` · contrato ${sel.contrato}`}</p>
        <p>{sel.objetivo}</p>
        {custos && <>
          <h2>Orçamento × realizado × comprometido</h2>
          <div className="cards">
            {[['Orçamento', custos.orcamento], ['Realizado', custos.realizado], ['Comprometido', custos.comprometido], ['Disponível', custos.disponivel], ['Receita contratada', custos.receita_contratada], ['Faturado', custos.faturado], ['Margem projetada', custos.margem_projetada]].map(([r, v]) =>
              <div key={r as string} className="card kpi"><div className="rotulo">{r}</div><div className="valor">{brl(v as number)}</div></div>)}
            <div className="card kpi"><div className="rotulo">Avanço físico</div><div className="valor">{num(custos.avanco_fisico, 1)}%</div></div>
          </div>
          <div className="tabela"><table><thead><tr><th>Categoria</th><th className="num">Realizado</th><th className="num">Comprometido</th></tr></thead>
            <tbody>{custos.categorias.map((c: any) => <tr key={c.categoria}><td>{c.categoria.replace(/_/g, ' ')}</td><td className="num">{brl(c.realizado)}</td><td className="num">{brl(c.comprometido)}</td></tr>)}</tbody></table></div>
          <div className="tabela"><table><thead><tr><th>Atividade</th><th className="num">Previsto</th><th className="num">Realizado</th><th className="num">Comprometido</th><th className="num">Desvio</th><th className="num">% concluído</th></tr></thead>
            <tbody>{custos.atividades.map((a: any) => <tr key={a.id ?? 'sem'} className={a.desvio > 0 ? 'alerta' : ''}><td>{a.codigo} - {a.entregavel}</td><td className="num">{brl(a.previsto)}</td><td className="num">{brl(a.realizado)}</td><td className="num">{brl(a.comprometido)}</td><td className="num">{brl(a.desvio)}</td><td className="num">{a.percentual_concluido === null ? '' : num(a.percentual_concluido, 0)}</td></tr>)}</tbody></table></div>
        </>}
        <h2>Equipe</h2>
        <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Função</th><th className="num">Dedicação</th><th>Início</th><th>Fim</th></tr></thead>
          <tbody>{sel.equipe.map((m: any) => <tr key={m.id}><td>{m.colaborador}</td><td>{m.funcao}</td><td className="num">{num(m.dedicacao_percentual, 0)}%</td><td>{dataBR(m.inicio)}</td><td>{dataBR(m.fim)}</td></tr>)}</tbody></table>
          {sel.equipe.length === 0 && <div className="vazio">Sem equipe.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {req && <Modal largo titulo={`Requisição de compra · ${sel.codigo}`} onFechar={() => setReq(null)}>
        {erro && <div className="erro">{erro}</div>}
        <ReqForm req={req} setReq={setReq} projetoId={String(sel.id)} cad={cad} />
        <div className="botoes"><button onClick={() => setReq(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/projetos/projetos/${sel.id}/requisicoes`, { body: { ...req, atividade_id: n(req.atividade_id), data_necessidade: req.data_necessidade || null,
          itens: req.itens.map((i: any) => ({ produto_id: n(i.produto_id), descricao: i.descricao, unidade: i.unidade || 'UN', quantidade: Number(i.quantidade), valor_estimado: Number(i.valor_estimado || 0) })) } }), setErro, async r => { setReq(null); await avisar(`Requisição ${r.numero} criada em Compras (${r.status.toLowerCase()})`); abrir(sel.id) })}>Requisitar</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Projeto ${form.codigo}` : 'Novo projeto'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label>Código *<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span2">Nome *<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label>Tipo<Opcoes valor={form.tipo_projeto} onChange={v => setForm({ ...form, tipo_projeto: v })} opcoes={TIPOS_PROJETO} /></label>
          <label className="span2">Cliente<Sel itens={cad.parceiros} value={form.cliente_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, cliente_id: v })} /></label>
          <label className="span2">Área solicitante<input value={form.area_solicitante} onChange={e => setForm({ ...form, area_solicitante: e.target.value })} /></label>
          <label className="span2">Patrocinador *<input value={form.patrocinador} onChange={e => setForm({ ...form, patrocinador: e.target.value })} /></label>
          <label className="span2">Gerente *<Sel itens={cad.usuarios} value={form.gerente_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, gerente_id: v })} /></label>
          <label className="span4">Objetivo *<textarea rows={2} value={form.objetivo} onChange={e => setForm({ ...form, objetivo: e.target.value })} /></label>
          <label>Data inicial<input type="date" value={form.data_inicio} onChange={e => setForm({ ...form, data_inicio: e.target.value })} /></label>
          <label>Fim previsto<input type="date" value={form.fim_previsto} onChange={e => setForm({ ...form, fim_previsto: e.target.value })} /></label>
          <label>Prioridade<Opcoes valor={form.prioridade} onChange={v => setForm({ ...form, prioridade: v })} opcoes={PRIORIDADES} /></label>
          <label className="span4">Local de execução{form.tipo_projeto === 'OBRA' && ' *'}<input value={form.local_execucao} onChange={e => setForm({ ...form, local_execucao: e.target.value })} /></label>
          <label className="span2">Centro de custo<Sel itens={apoio.centros} value={form.centro_custo_id} rotulo={c => `${c.codigo} - ${c.descricao}`} onChange={v => setForm({ ...form, centro_custo_id: v })} /></label>
          <label className="span2">Centro de resultado<input value={form.centro_resultado} onChange={e => setForm({ ...form, centro_resultado: e.target.value })} /></label>
          <label className="span2">Almoxarifado da obra<Sel itens={cad.locais} value={form.local_estoque_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_estoque_id: v })} /></label>
          <label>Contrato (id)<input type="number" value={form.contrato_id} onChange={e => setForm({ ...form, contrato_id: e.target.value })} /></label>
        </div>}
        <h3 className="secao-form">Valores e cálculos</h3>{<div className="form">
          <label>Orçamento *<input type="number" step="0.01" value={form.orcamento} onChange={e => setForm({ ...form, orcamento: e.target.value })} /></label>
          <label>Valor contratado<input type="number" step="0.01" value={form.valor_contratado} onChange={e => setForm({ ...form, valor_contratado: e.target.value })} /></label>
          <label>Moeda<Opcoes valor={form.moeda} onChange={v => setForm({ ...form, moeda: v })} opcoes={['BRL', 'USD', 'EUR']} /></label>
        </div>}
        <h3 className="secao-form">Equipe</h3>{<Grade cad={cad} linhas={form.equipe} setLinhas={l => setForm({ ...form, equipe: l })} nova={{ funcionario_id: '', funcao: '', dedicacao_percentual: 100, inicio: form.data_inicio, fim: '' }}
          colunas={[{ campo: 'funcionario_id', rotulo: 'Colaborador', itens: apoio.funcionarios, rotulo_item: rotFunc }, { campo: 'funcao', rotulo: 'Função' }, { campo: 'dedicacao_percentual', rotulo: 'Dedicação %', tipo: 'numero' }, { campo: 'inicio', rotulo: 'Início', tipo: 'data' }, { campo: 'fim', rotulo: 'Fim', tipo: 'data' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

function ReqForm({ req, setReq, projetoId, cad }: { req: any; setReq: (r: any) => void; projetoId: string; cad: ReturnType<typeof useCad> }) {
  const { atividades } = useApoio(projetoId)
  return <>
    <div className="form">
      <label className="span2">Atividade<Sel itens={atividades} value={req.atividade_id} rotulo={rotAtv} onChange={v => setReq({ ...req, atividade_id: v })} /></label>
      <label>Necessidade<input type="date" value={req.data_necessidade} onChange={e => setReq({ ...req, data_necessidade: e.target.value })} /></label>
      <label>Prioridade<Opcoes valor={req.prioridade} onChange={v => setReq({ ...req, prioridade: v })} opcoes={['BAIXA', 'MEDIA', 'ALTA', 'URGENTE']} /></label>
      <label>Tipo<Opcoes valor={req.tipo_necessidade} onChange={v => setReq({ ...req, tipo_necessidade: v })} opcoes={['MATERIAL', 'SERVICO', 'ATIVO']} /></label>
      <label className="span3">Justificativa *<input value={req.justificativa} onChange={e => setReq({ ...req, justificativa: e.target.value })} /></label>
      <label className="check span4"><input type="checkbox" checked={req.enviar_aprovacao} onChange={e => setReq({ ...req, enviar_aprovacao: e.target.checked })} /> Enviar para aprovação</label>
    </div>
    <Grade cad={cad} linhas={req.itens} setLinhas={l => setReq({ ...req, itens: l })} nova={{ produto_id: '', descricao: '', unidade: 'UN', quantidade: '', valor_estimado: '' }}
      colunas={[{ campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'descricao', rotulo: 'Descrição' }, { campo: 'unidade', rotulo: 'Un' }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }, { campo: 'valor_estimado', rotulo: 'Valor unitário', tipo: 'numero' }]} />
    <p className="muted">A requisição nasce em Compras com o centro de custo do projeto e consome o saldo do orçamento.</p>
  </>
}

// ---- ERP-0234 EAP --------------------------------------------------------------------------------------------

export function EapProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const [projeto, setProjeto] = useState('')
  const apoio = useApoio(projeto)
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(projeto ? `/projetos/atividades?${qs({ projeto_id: projeto, status })}` : '/projetos/atividades?projeto_id=0')
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/projetos/atividades/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any) => tentar(() => api(`/projetos/atividades/${sel.id}/${caminho}`, { body }), setErro, () => { carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/atividades/${form.id}` : '/projetos/atividades', { method: form.id ? 'PUT' : 'POST', body: {
    origem_tipo: form.origem_tipo || null, origem_id: form.origem_tipo ? n(form.origem_id) : null, // claude-2 — V10 B2 (AUT-035)
    projeto_id: Number(projeto), codigo: form.codigo, pai_id: n(form.pai_id), descricao: form.descricao, marco: form.marco, entregavel: form.entregavel, esforco_previsto: Number(form.esforco_previsto || 0),
    custo_previsto: Number(form.custo_previsto || 0), inicio_previsto: form.inicio_previsto || null, fim_previsto: form.fim_previsto || null,
    dependencias: form.dependencias.map((d: any) => ({ antecessora_id: n(d.antecessora_id), tipo: d.tipo || 'FS', defasagem_dias: Number(d.defasagem_dias || 0) })) } }), setErro, r => { setForm(null); carregar(); abrir(r.id) })
  return (
    <>
      <div className="topo"><h1>Estrutura analítica (EAP)</h1>{projeto && pode('PRJ_EAP', 'incluir') && <button className="primario" onClick={() => { setForm({ codigo: '', pai_id: '', descricao: '', marco: false, entregavel: '', esforco_previsto: 0, custo_previsto: 0, inicio_previsto: '', fim_previsto: '', dependencias: [] }) }}>Nova atividade</button>}</div>
      <div className="filtros"><label>Projeto<Sel itens={apoio.projetos} value={projeto} vazio="(escolha)" rotulo={rotProjeto} onChange={v => { setProjeto(v); setSel(null) }} /></label>
        <Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['PLANEJADA', 'EM_EXECUCAO', 'CONCLUIDA', 'CANCELADA']} /></div>
      <p className="muted">A soma do custo previsto das atividades raiz não passa do orçamento; a das filhas não passa da mãe. Dependências FS/SS/FF/SF com defasagem validam as datas e não podem formar ciclo. Atividade com subatividades é resumo e não recebe apontamento.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      {projeto && <div className="tabela"><table><thead><tr><th>Código</th><th>Atividade pai</th><th>Entregável</th><th>Marco</th><th className="num">Esforço (h)</th><th className="num">Custo previsto</th><th>Início</th><th>Fim</th><th className="num">% concluído</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => abrir(a.id)}><td>{a.resumo ? <b>{a.codigo}</b> : a.codigo}</td><td>{a.pai}</td><td>{a.entregavel}</td><td>{a.marco ? 'sim' : ''}</td><td className="num">{num(a.esforco_previsto, 1)}</td><td className="num">{brl(a.custo_previsto)}</td><td>{dataBR(a.inicio_previsto)}</td><td>{dataBR(a.fim_previsto)}</td><td className="num">{num(a.percentual_concluido, 0)}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">EAP vazia.</div>}</div>}
      {sel && <>
        <h2>{sel.codigo} · {sel.entregavel}{sel.resumo && ' · resumo'}{sel.previsao_estimada && ' · previsão estimada (evento externo)'}</h2>
        <div className="botoes">
          {sel.status === 'PLANEJADA' && pode('PRJ_EAP', 'alterar') && <button onClick={() => { setForm({ ...sel, pai_id: sel.pai_id ?? '', inicio_previsto: sel.inicio_previsto ?? '', fim_previsto: sel.fim_previsto ?? '', dependencias: sel.dependencias.map((d: any) => ({ antecessora_id: d.antecessora_id, tipo: d.tipo, defasagem_dias: d.defasagem_dias })) }) }}>Alterar</button>}
          {sel.status === 'PLANEJADA' && pode('PRJ_EAP', 'executar') && <button className="primario" onClick={() => acao('iniciar', { data: hoje() })}>Iniciar</button>}
          {sel.status === 'EM_EXECUCAO' && pode('PRJ_EAP', 'executar') && <><button onClick={async () => { const p = await pedirTexto('Percentual concluído:', String(sel.percentual_concluido)); if (p) acao('progresso', { percentual_concluido: Number(p) }) }}>Registrar avanço</button>
            <button className="primario" onClick={async () => (await confirmar('Concluir a atividade?')) && acao('concluir', { data: hoje() })}>Concluir</button></>}
          {['PLANEJADA', 'EM_EXECUCAO'].includes(sel.status) && pode('PRJ_EAP', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.status === 'PLANEJADA' && pode('PRJ_EAP', 'excluir') && <button className="perigo" onClick={async () => (await confirmar('Excluir a atividade?')) && tentar(() => api(`/projetos/atividades/${sel.id}`, { method: 'DELETE' }), setErro, () => { setSel(null); carregar() })}>Excluir</button>}
        </div>
        <p>{sel.descricao}</p>
        {sel.inicio_real && <p className="muted">Real: {dataBR(sel.inicio_real)} a {dataBR(sel.fim_real)}</p>}
        <div className="tabela"><table><thead><tr><th>Antecessora</th><th>Tipo</th><th className="num">Defasagem (dias)</th></tr></thead>
          <tbody>{sel.dependencias.map((d: any) => <tr key={d.id}><td>{d.antecessora}</td><td>{d.tipo}</td><td className="num">{d.defasagem_dias}</td></tr>)}</tbody></table>
          {sel.dependencias.length === 0 && <div className="vazio">Sem dependências.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Atividade ${form.codigo}` : 'Nova atividade'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label>Código *<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Atividade pai<Sel itens={apoio.atividades.filter(a => a.id !== form.id)} value={form.pai_id} rotulo={rotAtv} vazio="(raiz)" onChange={v => setForm({ ...form, pai_id: v })} /></label>
          <label className="span4">Descrição *<textarea rows={2} value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label className="span3">Entregável *<input value={form.entregavel} onChange={e => setForm({ ...form, entregavel: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.marco} onChange={e => setForm({ ...form, marco: e.target.checked })} /> Marco</label>
          <label>Início previsto<input type="date" value={form.inicio_previsto} onChange={e => setForm({ ...form, inicio_previsto: e.target.value })} /></label>
          <label>Fim previsto<input type="date" value={form.fim_previsto} onChange={e => setForm({ ...form, fim_previsto: e.target.value })} /></label>
          <label>Esforço previsto (h)<input type="number" step="0.5" value={form.esforco_previsto} onChange={e => setForm({ ...form, esforco_previsto: e.target.value })} /></label>
          <label>Documento de origem<select value={form.origem_tipo ?? ''} onChange={e => setForm({ ...form, origem_tipo: e.target.value })}><option value="">Nenhum</option><option value="ORDEM_COMPRA">Ordem de compra</option><option value="ORDEM_SERVICO">Ordem de serviço</option><option value="AMBIENTE_ENGENHARIA">Ambiente da engenharia</option></select></label>
          {form.origem_tipo && <label>Nº do documento<input type="number" value={form.origem_id ?? ''} onChange={e => setForm({ ...form, origem_id: e.target.value })} /></label>}
        </div>}
        <h3 className="secao-form">Valores e cálculos</h3>{<div className="form"><label>Custo previsto<input type="number" step="0.01" value={form.custo_previsto} onChange={e => setForm({ ...form, custo_previsto: e.target.value })} /></label></div>}
        <h3 className="secao-form">Dependências</h3>{<Grade cad={cad} linhas={form.dependencias} setLinhas={l => setForm({ ...form, dependencias: l })} nova={{ antecessora_id: '', tipo: 'FS', defasagem_dias: 0 }}
          colunas={[{ campo: 'antecessora_id', rotulo: 'Antecessora', itens: apoio.atividades.filter(a => a.id !== form.id), rotulo_item: rotAtv }, { campo: 'tipo', rotulo: 'Tipo', opcoes: ['FS', 'SS', 'FF', 'SF'] }, { campo: 'defasagem_dias', rotulo: 'Defasagem (dias)', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0235 Cronograma e marcos -------------------------------------------------------------------------------

export function CronogramaProjeto() {
  const { pode } = useAuth()
  const [projeto, setProjeto] = useState('')
  const apoio = useApoio(projeto)
  const [c, setC] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [form, setForm] = useState<any>(null)
  const carregar = () => { if (projeto) api(`/projetos/projetos/${projeto}/cronograma`).then(setC).catch(e => setErro(e.message)); else setC(null) }
  useEffect(carregar, [projeto])
  const acaoMarco = (id: number, caminho: string, body: any) => tentar(() => api(`/projetos/marcos/${id}/${caminho}`, { body }), setErro, carregar)
  const salvar = () => tentar(() => api(form.id ? `/projetos/marcos/${form.id}` : '/projetos/marcos', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: Number(projeto), atividade_id: n(form.atividade_id), descricao: form.descricao, data_alvo: form.data_alvo, criterio_aceite: form.criterio_aceite } }), setErro, () => { setForm(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Cronograma e marcos</h1>{projeto && pode('PRJ_CRONOGRAMA', 'incluir') && <button className="primario" onClick={() => setForm({ atividade_id: '', descricao: '', data_alvo: hoje(30), criterio_aceite: '' })}>Novo marco</button>}</div>
      <div className="filtros"><label>Projeto<Sel itens={apoio.projetos} value={projeto} vazio="(escolha)" rotulo={rotProjeto} onChange={setProjeto} /></label></div>
      <p className="muted">Datas cedo e tarde calculadas pelas dependências; folga zero marca o caminho crítico. As datas previstas são editadas na EAP.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      {c && <>
        <p className={c.fim_calculado > c.fim_previsto ? 'aviso' : 'muted'}>Início {dataBR(c.inicio)} · fim calculado {dataBR(c.fim_calculado)} · fim previsto {dataBR(c.fim_previsto)} · caminho crítico: {c.caminho_critico.join(' → ') || '—'}</p>
        <div className="tabela"><table><thead><tr><th>Tarefa</th><th>Início previsto</th><th>Fim previsto</th><th>Início real</th><th>Fim real</th><th className="num">Duração</th><th>Dependências</th><th className="num">Folga</th><th>Crítico</th><th className="num">%</th><th>Situação</th></tr></thead>
          <tbody>{c.atividades.map((a: any) => <tr key={a.id} className={a.atrasada ? 'alerta' : ''}><td>{a.resumo ? <b>{a.codigo} {a.entregavel}</b> : `${a.codigo} ${a.entregavel}`}{a.marco && ' ◆'}</td><td>{dataBR(a.inicio_previsto)}</td><td>{dataBR(a.fim_previsto)}</td><td>{dataBR(a.inicio_real)}</td><td>{dataBR(a.fim_real)}</td>
            <td className="num">{a.duracao ?? ''}</td><td>{a.dependencias}</td><td className="num">{a.folga ?? ''}</td><td>{a.caminho_critico ? 'sim' : ''}</td><td className="num">{num(a.percentual_concluido, 0)}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
          {c.atividades.length === 0 && <div className="vazio">EAP vazia.</div>}</div>
        <h2>Marcos</h2>
        <div className="tabela"><table><thead><tr><th>Descrição</th><th>Data alvo</th><th>Critério de aceite</th><th>Atingido</th><th>Evidência</th><th>Situação</th><th /></tr></thead>
          <tbody>{c.marcos.map((m: any) => <tr key={m.id} className={m.atrasado ? 'alerta' : ''}><td>{m.descricao}</td><td>{dataBR(m.data_alvo)}{m.atrasado && ' (atrasado)'}</td><td>{m.criterio_aceite}</td><td>{dataBR(m.data_atingido)}</td><td>{m.evidencia}</td><td><Situacao s={m.status} /></td>
            <td>{m.status === 'PENDENTE' && <>
              {pode('PRJ_CRONOGRAMA', 'alterar') && <button className="pequeno" onClick={() => setForm({ id: m.id, atividade_id: m.atividade_id ?? '', descricao: m.descricao, data_alvo: m.data_alvo, criterio_aceite: m.criterio_aceite })}>Alterar</button>}
              {pode('PRJ_CRONOGRAMA', 'atingir') && <button className="pequeno" onClick={async () => { const ev = await pedirTexto('Evidência do marco:'); if (ev && ev.trim().length >= 2) acaoMarco(m.id, 'atingir', { evidencia: ev.trim() }) }}>Atingir</button>}
              {pode('PRJ_CRONOGRAMA', 'cancelar') && <button className="pequeno perigo" onClick={async () => { const mo = await pedirMotivo('Motivo do cancelamento:'); if (mo) acaoMarco(m.id, 'cancelar', { motivo: mo }) }}>Cancelar</button>}</>}</td></tr>)}</tbody></table>
          {c.marcos.length === 0 && <div className="vazio">Sem marcos.</div>}</div>
      </>}
      {form && <Modal estreito titulo={form.id ? 'Alterar marco' : 'Novo marco'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Descrição *<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label className="span2">Data alvo<input type="date" value={form.data_alvo} onChange={e => setForm({ ...form, data_alvo: e.target.value })} /></label>
          <label className="span2">Atividade<Sel itens={apoio.atividades} value={form.atividade_id} rotulo={rotAtv} onChange={v => setForm({ ...form, atividade_id: v })} /></label>
          <label className="span4">Critério de aceite *<input value={form.criterio_aceite} onChange={e => setForm({ ...form, criterio_aceite: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0236 Alocação de recursos ------------------------------------------------------------------------------

export function AlocacoesProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '' })
  const [formProjeto, setFormProjeto] = useState('')
  const apoio = useApoio(formProjeto || filtro.projeto_id)
  const { lista, carregar, erro, setErro } = useLista(`/projetos/alocacoes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/projetos/alocacoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/alocacoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/projetos/alocacoes/${form.id}` : '/projetos/alocacoes', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), atividade_id: n(form.atividade_id), papel: form.papel, funcionario_id: n(form.funcionario_id), horas_previstas: Number(form.horas_previstas), taxa_custo: n(form.taxa_custo), observacao: form.observacao || null,
    semanas: form.semanas.map((s: any) => ({ semana: s.semana, horas: Number(s.horas), centro_custo_id: n(s.centro_custo_id) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const segunda = () => { const d = new Date(); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d.toISOString().slice(0, 10) }
  return (
    <>
      <div className="topo"><h1>Alocação de recursos</h1>{pode('PRJ_ALOCACOES', 'incluir') && <button className="primario" onClick={() => { setFormProjeto(filtro.projeto_id); setForm({ projeto_id: filtro.projeto_id, atividade_id: '', papel: '', funcionario_id: '', horas_previstas: '', taxa_custo: '', observacao: '', semanas: [{ semana: segunda(), horas: '', centro_custo_id: '' }] }) }}>Nova alocação</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'CONFIRMADA', 'ENCERRADA', 'CANCELADA']} /></div>
      <p className="muted">As horas semanais somam as horas previstas. Na confirmação, a semana que passar da capacidade do colaborador (somadas as alocações confirmadas em todos os projetos) é recusada.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Projeto</th><th>Papel</th><th>Colaborador</th><th>Atividade</th><th className="num">Horas previstas</th><th className="num">Taxa</th><th className="num">Semanas</th><th>Conflito</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}${a.conflito ? ' alerta' : ''}`} onClick={() => abrir(a.id)}><td>{a.projeto}</td><td>{a.papel}</td><td>{a.colaborador}</td><td>{a.atividade}</td><td className="num">{num(a.horas_previstas, 1)}</td><td className="num">{a.taxa_custo === null ? 'padrão' : brl(a.taxa_custo)}</td><td className="num">{a.semanas}</td><td>{a.conflito ? 'sim' : ''}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma alocação.</div>}</div>
      {sel && <>
        <h2>{sel.colaborador} · {sel.papel} · {sel.projeto}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PRJ_ALOCACOES', 'alterar') && <button onClick={() => { setFormProjeto(String(sel.projeto_id)); setForm({ ...sel, atividade_id: sel.atividade_id ?? '', taxa_custo: sel.taxa_custo ?? '', observacao: sel.observacao ?? '', semanas: sel.semanas.map((s: any) => ({ semana: s.semana, horas: s.horas, centro_custo_id: s.centro_custo_id ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_ALOCACOES', 'confirmar') && <button className="primario" onClick={() => acao('confirmar')}>Confirmar</button>}
          {sel.status === 'CONFIRMADA' && pode('PRJ_ALOCACOES', 'encerrar') && <button onClick={async () => { const m = await pedirMotivo('Motivo do encerramento:'); if (m) acao('encerrar', { motivo: m }) }}>Encerrar</button>}
          {['RASCUNHO', 'CONFIRMADA'].includes(sel.status) && pode('PRJ_ALOCACOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Semana</th><th className="num">Horas</th><th className="num">Outras alocações</th><th className="num">Capacidade</th><th className="num">Disponibilidade</th><th>Conflito</th></tr></thead>
          <tbody>{sel.conflitos.map((c: any) => <tr key={c.semana} className={c.conflito ? 'alerta' : ''}><td>{dataBR(c.semana)}</td><td className="num">{num(c.horas, 1)}</td><td className="num">{num(c.outras_alocacoes, 1)}</td><td className="num">{num(c.capacidade, 1)}</td><td className="num">{num(c.disponibilidade, 1)}</td><td>{c.conflito ? 'sim' : ''}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? 'Alterar alocação' : 'Nova alocação'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { setFormProjeto(v); setForm({ ...form, projeto_id: v, atividade_id: '' }) }} /></label>
          <label className="span2">Atividade<Sel itens={apoio.atividades} value={form.atividade_id} rotulo={rotAtv} onChange={v => setForm({ ...form, atividade_id: v })} /></label>
          <label className="span2">Papel *<input value={form.papel} onChange={e => setForm({ ...form, papel: e.target.value })} /></label>
          <label className="span2">Colaborador *<Sel itens={apoio.funcionarios} value={form.funcionario_id} rotulo={rotFunc} onChange={v => setForm({ ...form, funcionario_id: v })} /></label>
          <label>Horas previstas *<input type="number" step="0.5" value={form.horas_previstas} onChange={e => setForm({ ...form, horas_previstas: e.target.value })} /></label>
          <label className="span3">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>}
        <h3 className="secao-form">Valores e cálculos</h3>{<div className="form"><label>Taxa de custo (R$/h)<input type="number" step="0.01" placeholder="parâmetro" value={form.taxa_custo} onChange={e => setForm({ ...form, taxa_custo: e.target.value })} /></label></div>}
        <h3 className="secao-form">Alocações</h3>{<Grade cad={cad} linhas={form.semanas} setLinhas={l => setForm({ ...form, semanas: l })} nova={{ semana: '', horas: '', centro_custo_id: '' }}
          colunas={[{ campo: 'semana', rotulo: 'Semana (segunda)', tipo: 'data' }, { campo: 'horas', rotulo: 'Horas', tipo: 'numero' }, { campo: 'centro_custo_id', rotulo: 'Centro de custo', itens: apoio.centros, rotulo_item: c => `${c.codigo} - ${c.descricao}` }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0237 Apontamento de horas --------------------------------------------------------------------------------

export function ApontamentosProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '', de: '', ate: '' })
  const [formProjeto, setFormProjeto] = useState('')
  const apoio = useApoio(formProjeto || filtro.projeto_id)
  const { lista, carregar, erro, setErro } = useLista(`/projetos/apontamentos?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/projetos/apontamentos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/apontamentos/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, () => { carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/apontamentos/${form.id}` : '/projetos/apontamentos', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), atividade_id: n(form.atividade_id), funcionario_id: n(form.funcionario_id), data_trabalho: form.data_trabalho, horas_efetivas: Number(form.horas_efetivas), tipo_apontamento: form.tipo_apontamento,
    atividade_executada: form.atividade_executada, taxa_aprovada: n(form.taxa_aprovada), eventos: form.eventos.map((e: any) => ({ horas: Number(e.horas), descricao: e.descricao, conta_custo_id: n(e.conta_custo_id) })) } }),
    setErro, r => { setForm(null); carregar(); abrir(r.id) })
  return (
    <>
      <div className="topo"><h1>Apontamento de horas</h1>{pode('PRJ_APONTAMENTOS', 'incluir') && <button className="primario" onClick={() => { setFormProjeto(filtro.projeto_id); setForm({ projeto_id: filtro.projeto_id, atividade_id: '', funcionario_id: '', data_trabalho: hoje(), horas_efetivas: '', tipo_apontamento: 'NORMAL', atividade_executada: '', taxa_aprovada: '', eventos: [] }) }}>Novo apontamento</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'ENVIADO', 'APROVADO', 'REPROVADO', 'ESTORNADO']} />
        <label>De<input type="date" value={filtro.de} onChange={e => setFiltro({ ...filtro, de: e.target.value })} /></label><label>Até<input type="date" value={filtro.ate} onChange={e => setFiltro({ ...filtro, ate: e.target.value })} /></label></div>
      <p className="muted">Só colaborador da equipe ou alocado aponta, em tarefa folha da EAP e até 24 h por dia. A taxa vem da alocação confirmada ou do parâmetro. Aprovado por outro usuário, o custo é apropriado no projeto (e na contabilidade, se as contas estiverem parametrizadas).</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Projeto</th><th>Tarefa</th><th>Colaborador</th><th>Tipo</th><th className="num">Horas</th><th className="num">Taxa</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => abrir(a.id)}><td>{a.numero}</td><td>{dataBR(a.data_trabalho)}</td><td>{a.projeto}</td><td>{a.tarefa}</td><td>{a.colaborador}</td><td>{a.tipo_apontamento}</td><td className="num">{num(a.horas_efetivas, 2)}</td><td className="num">{brl(a.taxa_aprovada)}</td><td className="num">{brl(a.valor)}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum apontamento.</div>}</div>
      {sel && <>
        <h2>Apontamento {sel.numero} · {sel.colaborador}{sel.aprovador && ` · aprovado por ${sel.aprovador}`}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {['RASCUNHO', 'REPROVADO'].includes(sel.status) && pode('PRJ_APONTAMENTOS', 'alterar') && <button onClick={() => { setFormProjeto(String(sel.projeto_id)); setForm({ ...sel, taxa_aprovada: sel.taxa_aprovada ?? '', eventos: sel.eventos.map((e: any) => ({ horas: e.horas, descricao: e.descricao, conta_custo_id: e.conta_custo_id ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_APONTAMENTOS', 'enviar') && <button className="primario" onClick={() => acao('enviar')}>Enviar para aprovação</button>}
          {sel.status === 'ENVIADO' && pode('PRJ_APONTAMENTOS', 'aprovar') && <button className="primario" onClick={() => acao('aprovar')}>Aprovar</button>}
          {sel.status === 'ENVIADO' && pode('PRJ_APONTAMENTOS', 'reprovar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da reprovação:'); if (m) acao('reprovar', { motivo: m }) }}>Reprovar</button>}
          {sel.status === 'APROVADO' && pode('PRJ_APONTAMENTOS', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) acao('estornar', { motivo: m }) }}>Estornar</button>}
        </div>
        <p>{sel.atividade_executada}</p>
        <div className="tabela"><table><thead><tr><th>Descrição</th><th className="num">Horas</th><th>Conta de custo</th></tr></thead>
          <tbody>{sel.eventos.map((e: any) => <tr key={e.id}><td>{e.descricao}</td><td className="num">{num(e.horas, 2)}</td><td>{e.conta_custo_id ?? 'parâmetro'}</td></tr>)}</tbody></table>
          {sel.eventos.length === 0 && <div className="vazio">Sem detalhamento por evento.</div>}</div>
        <Eventos eventos={sel.trilha} />
      </>}
      {form && <Modal largo titulo={form.id ? `Apontamento ${form.numero}` : 'Novo apontamento'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { setFormProjeto(v); setForm({ ...form, projeto_id: v, atividade_id: '' }) }} /></label>
          <label className="span2">Tarefa *<Sel itens={apoio.atividades.filter(a => !a.resumo && a.status === 'EM_EXECUCAO' || a.id === form.atividade_id)} value={form.atividade_id} rotulo={rotAtv} onChange={v => setForm({ ...form, atividade_id: v })} /></label>
          <label className="span2">Colaborador *<Sel itens={apoio.funcionarios} value={form.funcionario_id} rotulo={rotFunc} onChange={v => setForm({ ...form, funcionario_id: v })} /></label>
          <label>Data do trabalho<input type="date" value={form.data_trabalho} onChange={e => setForm({ ...form, data_trabalho: e.target.value })} /></label>
          <label>Horas efetivas *<input type="number" step="0.25" value={form.horas_efetivas} onChange={e => setForm({ ...form, horas_efetivas: e.target.value })} /></label>
          <label>Tipo<Opcoes valor={form.tipo_apontamento} onChange={v => setForm({ ...form, tipo_apontamento: v })} opcoes={['NORMAL', 'EXTRA', 'DESLOCAMENTO', 'RETRABALHO']} /></label>
          <label className="span3">Atividade executada *<input value={form.atividade_executada} onChange={e => setForm({ ...form, atividade_executada: e.target.value })} /></label>
        </div>}
        <h3 className="secao-form">Valores e cálculos</h3>{<div className="form"><label>Taxa aprovada (R$/h)<input type="number" step="0.01" placeholder="alocação ou parâmetro" value={form.taxa_aprovada} onChange={e => setForm({ ...form, taxa_aprovada: e.target.value })} /></label></div>}
        <h3 className="secao-form">Eventos</h3>{<><Grade cad={cad} linhas={form.eventos} setLinhas={l => setForm({ ...form, eventos: l })} nova={{ horas: '', descricao: '', conta_custo_id: '' }}
          colunas={[{ campo: 'horas', rotulo: 'Horas', tipo: 'numero' }, { campo: 'descricao', rotulo: 'Descrição' }, { campo: 'conta_custo_id', rotulo: 'Conta de custo', itens: cad.contas, rotulo_item: cad.rotConta }]} />
          <p className="muted">Se houver eventos, a soma das horas deve bater com as horas efetivas.</p></>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0238 Despesas e consumo de material ----------------------------------------------------------------------

export function DespesasProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '', categoria: '' })
  const [formProjeto, setFormProjeto] = useState('')
  const apoio = useApoio(formProjeto || filtro.projeto_id)
  const { lista, carregar, erro, setErro } = useLista(`/projetos/despesas?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/projetos/despesas/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/despesas/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, () => { carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/despesas/${form.id}` : '/projetos/despesas', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), atividade_id: n(form.atividade_id), origem: form.origem, categoria: form.categoria, fornecedor_id: n(form.fornecedor_id), documento_fiscal: form.documento_fiscal || null,
    data_competencia: form.data_competencia, vencimento: form.vencimento || null, itens: form.itens.map((i: any) => ({ documento: i.documento, tipo: i.tipo, descricao: i.descricao || null, valor: Number(i.valor) })) } }),
    setErro, r => { setForm(null); carregar(); abrir(r.id) })
  return (
    <>
      <div className="topo"><h1>Despesas do projeto</h1>{pode('PRJ_DESPESAS', 'incluir') && <button className="primario" onClick={() => { setFormProjeto(filtro.projeto_id); setForm({ projeto_id: filtro.projeto_id, atividade_id: '', origem: '', categoria: 'SERVICO', fornecedor_id: '', documento_fiscal: '', data_competencia: hoje(), vencimento: '', itens: [{ documento: '', tipo: 'SERVICO', descricao: '', valor: '' }] }) }}>Nova despesa</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'APROVADA', 'LANCADA', 'CANCELADA']} />
        <Lista rotulo="Categoria" valor={filtro.categoria} onChange={v => setFiltro({ ...filtro, categoria: v })} opcoes={CAT_DESPESA} /></div>
      <p className="muted">Aprovada por outro usuário, a despesa compromete o orçamento (recusada se passar do saldo). Lançada, vira custo incorrido, gera o título a pagar ao fornecedor e é apropriada na contabilidade.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Projeto</th><th>Origem</th><th>Categoria</th><th>Fornecedor</th><th>Documento fiscal</th><th>Competência</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(d => <tr key={d.id} className={`clicavel${sel?.id === d.id ? ' selecionada' : ''}`} onClick={() => abrir(d.id)}><td>{d.numero}</td><td>{d.projeto}</td><td>{d.origem}</td><td>{d.categoria}</td><td>{d.fornecedor}</td><td>{d.documento_fiscal}</td><td>{dataBR(d.data_competencia)}</td><td className="num">{brl(d.valor_total)}</td><td><Situacao s={d.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma despesa.</div>}</div>
      {sel && <>
        <h2>Despesa {sel.numero} · {sel.projeto}{sel.atividade && ` · ${sel.atividade}`}{sel.titulo_id && ` · título a pagar #${sel.titulo_id}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PRJ_DESPESAS', 'alterar') && <button onClick={() => { setFormProjeto(String(sel.projeto_id)); setForm({ ...sel, atividade_id: sel.atividade_id ?? '', fornecedor_id: sel.fornecedor_id ?? '', documento_fiscal: sel.documento_fiscal ?? '', vencimento: sel.vencimento ?? '', itens: sel.itens.map((i: any) => ({ documento: i.documento, tipo: i.tipo, descricao: i.descricao ?? '', valor: i.valor })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_DESPESAS', 'aprovar') && <button className="primario" onClick={() => acao('aprovar')}>Aprovar</button>}
          {sel.status === 'APROVADA' && pode('PRJ_DESPESAS', 'lancar') && <button className="primario" onClick={async () => (await confirmar('Lançar a despesa (título e apropriação)?')) && acao('lancar')}>Lançar</button>}
          {sel.status !== 'CANCELADA' && pode('PRJ_DESPESAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">Comprometido {brl(sel.valor_comprometido)} · incorrido {brl(sel.valor_incorrido)}{sel.aprovador && ` · aprovada por ${sel.aprovador}`}{sel.motivo && ` · ${sel.motivo}`}</p>
        <div className="tabela"><table><thead><tr><th>Documento</th><th>Tipo</th><th>Descrição</th><th className="num">Valor</th><th>Situação</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.documento}</td><td>{i.tipo}</td><td>{i.descricao}</td><td className="num">{brl(i.valor)}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Despesa ${form.numero}` : 'Nova despesa'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { setFormProjeto(v); setForm({ ...form, projeto_id: v, atividade_id: '' }) }} /></label>
          <label className="span2">Atividade<Sel itens={apoio.atividades} value={form.atividade_id} rotulo={rotAtv} onChange={v => setForm({ ...form, atividade_id: v })} /></label>
          <label className="span2">Solicitação / lançamento de origem *<input value={form.origem} onChange={e => setForm({ ...form, origem: e.target.value })} /></label>
          <label>Categoria<Opcoes valor={form.categoria} onChange={v => setForm({ ...form, categoria: v })} opcoes={CAT_DESPESA} /></label>
          <label className="span2">Fornecedor<Sel itens={cad.parceiros} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label>Vencimento<input type="date" value={form.vencimento} onChange={e => setForm({ ...form, vencimento: e.target.value })} /></label>
        </div>}
        <h3 className="secao-form">Fiscal e tributário</h3>{<div className="form"><label className="span2">Documento fiscal<input value={form.documento_fiscal} onChange={e => setForm({ ...form, documento_fiscal: e.target.value })} /></label>
          <p className="span4 muted">Material ou serviço de fornecedor exige o documento fiscal.</p></div>}
        <h3 className="secao-form">Contábil e rateios</h3>{<div className="form"><label>Data de competência<input type="date" value={form.data_competencia} onChange={e => setForm({ ...form, data_competencia: e.target.value })} /></label></div>}
        <h3 className="secao-form">Despesas</h3>{<Grade cad={cad} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ documento: '', tipo: form.categoria, descricao: '', valor: '' }}
          colunas={[{ campo: 'documento', rotulo: 'Documento' }, { campo: 'tipo', rotulo: 'Tipo', opcoes: CAT_DESPESA }, { campo: 'descricao', rotulo: 'Descrição' }, { campo: 'valor', rotulo: 'Valor', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

export function ConsumosProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '' })
  const [formProjeto, setFormProjeto] = useState('')
  const apoio = useApoio(formProjeto || filtro.projeto_id)
  const { lista, carregar, erro, setErro } = useLista(`/projetos/consumos?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/projetos/consumos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/consumos/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/projetos/consumos/${form.id}` : '/projetos/consumos', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), atividade_id: n(form.atividade_id), local_id: n(form.local_id), data: form.data, responsavel: form.responsavel,
    linhas: form.linhas.map((l: any) => ({ produto_id: n(l.produto_id), quantidade: Number(l.quantidade), lote_id: n(l.lote_id) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Consumo de material da obra</h1>{pode('PRJ_CONSUMOS', 'incluir') && <button className="primario" onClick={() => { setFormProjeto(filtro.projeto_id); setForm({ projeto_id: filtro.projeto_id, atividade_id: '', local_id: '', data: hoje(), responsavel: '', linhas: [{ produto_id: '', quantidade: '' }] }) }}>Novo consumo</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'BAIXADO', 'ESTORNADO', 'CANCELADO']} /></div>
      <p className="muted">A baixa sai do estoque pelo custo médio (local do consumo ou almoxarifado da obra) e entra como custo realizado do projeto; o estorno devolve ao estoque.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Projeto</th><th>Atividade</th><th>Local</th><th>Data</th><th>Responsável</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.projeto}</td><td>{c.atividade}</td><td>{c.local}</td><td>{dataBR(c.data)}</td><td>{c.responsavel}</td><td className="num">{brl(c.valor_total)}</td><td><Situacao s={c.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum consumo.</div>}</div>
      {sel && <>
        <h2>Consumo {sel.numero} · {sel.projeto}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PRJ_CONSUMOS', 'alterar') && <button onClick={() => { setFormProjeto(String(sel.projeto_id)); setForm({ ...sel, atividade_id: sel.atividade_id ?? '', local_id: sel.local_id ?? '', linhas: sel.linhas.map((l: any) => ({ produto_id: l.produto_id, quantidade: l.quantidade, lote_id: l.lote_id ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_CONSUMOS', 'baixar') && <button className="primario" onClick={async () => (await confirmar('Baixar o material do estoque?')) && acao('baixar')}>Baixar</button>}
          {sel.status === 'BAIXADO' && pode('PRJ_CONSUMOS', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) acao('estornar', { motivo: m }) }}>Estornar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_CONSUMOS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Quantidade</th><th className="num">Custo unitário</th><th className="num">Valor</th></tr></thead>
          <tbody>{sel.linhas.map((l: any) => <tr key={l.id}><td>{l.produto}</td><td className="num">{num(l.quantidade, 4)}</td><td className="num">{l.custo_unitario === null ? '' : num(l.custo_unitario, 4)}</td><td className="num">{l.valor === null ? '' : brl(l.valor)}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Consumo ${form.numero}` : 'Novo consumo'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { setFormProjeto(v); setForm({ ...form, projeto_id: v, atividade_id: '' }) }} /></label>
          <label className="span2">Atividade<Sel itens={apoio.atividades} value={form.atividade_id} rotulo={rotAtv} onChange={v => setForm({ ...form, atividade_id: v })} /></label>
          <label className="span2">Local<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} vazio="(almoxarifado da obra)" onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Data<input type="date" value={form.data} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
          <label>Responsável *<input value={form.responsavel} onChange={e => setForm({ ...form, responsavel: e.target.value })} /></label>
        </div>
        <Grade cad={cad} linhas={form.linhas} setLinhas={l => setForm({ ...form, linhas: l })} nova={{ produto_id: '', quantidade: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0239 Medição de obra e contrato ---------------------------------------------------------------------------

export function MedicoesProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '' })
  const [formProjeto, setFormProjeto] = useState('')
  const apoio = useApoio(formProjeto || filtro.projeto_id)
  const { lista, carregar, erro, setErro } = useLista(`/projetos/medicoes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [boletim, setBoletim] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => { api(`/projetos/medicoes/${id}`).then(setSel).catch(e => setErro(e.message)); api(`/projetos/medicoes/${id}/boletim`).then(setBoletim).catch(() => setBoletim(null)) }
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/medicoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, () => { carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/medicoes/${form.id}` : '/projetos/medicoes', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), contrato_id: n(form.contrato_id), atividade_id: n(form.atividade_id), periodo_inicio: form.periodo_inicio, periodo_fim: form.periodo_fim, percentual_fisico_medido: Number(form.percentual_fisico_medido),
    unidade: form.unidade || 'UN', evidencia: form.evidencia || null, fiscal_responsavel_id: n(form.fiscal_responsavel_id),
    itens: form.itens.map((i: any) => ({ servico: i.servico, unidade: i.unidade || 'UN', qtd_contratada: Number(i.qtd_contratada), qtd_medida: Number(i.qtd_medida), preco_unitario: Number(i.preco_unitario) })) } }),
    setErro, r => { setForm(null); carregar(); abrir(r.id) })
  return (
    <>
      <div className="topo"><h1>Medição de obra e contrato</h1>{pode('PRJ_MEDICOES', 'incluir') && <button className="primario" onClick={() => { setFormProjeto(filtro.projeto_id); setForm({ projeto_id: filtro.projeto_id, contrato_id: '', atividade_id: '', periodo_inicio: hoje(-30), periodo_fim: hoje(), percentual_fisico_medido: '', unidade: 'UN', evidencia: '', fiscal_responsavel_id: '', itens: [{ servico: '', unidade: 'UN', qtd_contratada: '', qtd_medida: '', preco_unitario: '' }] }) }}>Nova medição</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'EM_APROVACAO', 'APROVADA', 'REPROVADA', 'FATURADA', 'CANCELADA']} /></div>
      <p className="muted">O medido acumulado por serviço não passa do contratado e o físico não regride. Com evidência, vai para o fiscal responsável (outro usuário) aprovar; faturada, gera o título a receber do cliente e a receita.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Projeto</th><th>Etapa</th><th>Período</th><th className="num">% físico</th><th>Fiscal</th><th className="num">Valor</th><th>Vencimento</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(m => <tr key={m.id} className={`clicavel${sel?.id === m.id ? ' selecionada' : ''}`} onClick={() => abrir(m.id)}><td>{m.numero}</td><td>{m.projeto}</td><td>{m.etapa}</td><td>{dataBR(m.periodo_inicio)} a {dataBR(m.periodo_fim)}</td><td className="num">{num(m.percentual_fisico_medido, 1)}</td><td>{m.fiscal}</td><td className="num">{brl(m.valor_medicao)}</td><td>{dataBR(m.vencimento)}</td><td><Situacao s={m.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma medição.</div>}</div>
      {sel && <>
        <h2>Medição {sel.numero} · {sel.projeto}{sel.titulo_id && ` · título a receber #${sel.titulo_id}`}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {['RASCUNHO', 'REPROVADA'].includes(sel.status) && pode('PRJ_MEDICOES', 'alterar') && <button onClick={() => { setFormProjeto(String(sel.projeto_id)); setForm({ ...sel, contrato_id: sel.contrato_id ?? '', atividade_id: sel.atividade_id ?? '', evidencia: sel.evidencia ?? '', itens: sel.itens.map((i: any) => ({ servico: i.servico, unidade: i.unidade, qtd_contratada: i.qtd_contratada, qtd_medida: i.qtd_medida, preco_unitario: i.preco_unitario })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_MEDICOES', 'enviar') && <button className="primario" onClick={() => acao('enviar')}>Enviar ao fiscal</button>}
          {sel.status === 'EM_APROVACAO' && pode('PRJ_MEDICOES', 'aprovar') && <button className="primario" onClick={() => acao('aprovar')}>Aprovar</button>}
          {sel.status === 'EM_APROVACAO' && pode('PRJ_MEDICOES', 'reprovar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da reprovação:'); if (m) acao('reprovar', { motivo: m }) }}>Reprovar</button>}
          {sel.status === 'APROVADA' && pode('PRJ_MEDICOES', 'faturar') && <button className="primario" onClick={async () => { const v = await pedirTexto('Vencimento (AAAA-MM-DD, vazio = prazo do parâmetro):', ''); if (v !== null) acao('faturar', { vencimento: v || null }) }}>Faturar</button>}
          {sel.status !== 'CANCELADA' && sel.status !== 'FATURADA' && pode('PRJ_MEDICOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        {boletim && <>
          <p className="muted">Boletim: anterior {brl(boletim.valor_anterior)} · esta medição {brl(boletim.valor_medicao)} · acumulado {brl(boletim.valor_acumulado)}{boletim.saldo_contrato !== null && ` · saldo do contrato ${brl(boletim.saldo_contrato)}`}{boletim.evidencia && ` · evidência ${boletim.evidencia}`}</p>
          <div className="tabela"><table><thead><tr><th>Serviço</th><th>Un</th><th className="num">Contratado</th><th className="num">Acum. anterior</th><th className="num">Medido</th><th className="num">Acumulado</th><th className="num">Saldo</th><th className="num">%</th><th className="num">Preço</th><th className="num">Valor</th></tr></thead>
            <tbody>{boletim.itens.map((i: any) => <tr key={i.servico}><td>{i.servico}</td><td>{i.unidade}</td><td className="num">{num(i.qtd_contratada, 2)}</td><td className="num">{num(i.acumulado_anterior, 2)}</td><td className="num">{num(i.medido, 2)}</td><td className="num">{num(i.acumulado, 2)}</td><td className="num">{num(i.saldo, 2)}</td><td className="num">{num(i.percentual, 1)}</td><td className="num">{brl(i.preco_unitario)}</td><td className="num">{brl(i.valor)}</td></tr>)}</tbody></table></div>
        </>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Medição ${form.numero}` : 'Nova medição'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { setFormProjeto(v); setForm({ ...form, projeto_id: v, atividade_id: '' }) }} /></label>
          <label className="span2">Etapa<Sel itens={apoio.atividades} value={form.atividade_id} rotulo={rotAtv} onChange={v => setForm({ ...form, atividade_id: v })} /></label>
          <label>Contrato (id)<input type="number" value={form.contrato_id} onChange={e => setForm({ ...form, contrato_id: e.target.value })} /></label>
          <label>Início<input type="date" value={form.periodo_inicio} onChange={e => setForm({ ...form, periodo_inicio: e.target.value })} /></label>
          <label>Fim<input type="date" value={form.periodo_fim} onChange={e => setForm({ ...form, periodo_fim: e.target.value })} /></label>
          <label>% físico acumulado *<input type="number" step="0.01" value={form.percentual_fisico_medido} onChange={e => setForm({ ...form, percentual_fisico_medido: e.target.value })} /></label>
          <label className="span4">Evidência (relatório fotográfico, diário de obra)<input value={form.evidencia} onChange={e => setForm({ ...form, evidencia: e.target.value })} /></label>
        </div>}
        <h3 className="secao-form">Fiscal e tributário</h3>{<div className="form"><label className="span2">Fiscal responsável *<Sel itens={cad.usuarios} value={form.fiscal_responsavel_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, fiscal_responsavel_id: v })} /></label></div>}
        <h3 className="secao-form">Itens medição</h3>{<Grade cad={cad} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ servico: '', unidade: 'UN', qtd_contratada: '', qtd_medida: '', preco_unitario: '' }}
          colunas={[{ campo: 'servico', rotulo: 'Serviço' }, { campo: 'unidade', rotulo: 'Un' }, { campo: 'qtd_contratada', rotulo: 'Qtd contratada', tipo: 'numero' }, { campo: 'qtd_medida', rotulo: 'Qtd medida', tipo: 'numero' }, { campo: 'preco_unitario', rotulo: 'Preço unitário', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0240 Mudança de escopo ------------------------------------------------------------------------------------

export function MudancasEscopo() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '' })
  const [formProjeto, setFormProjeto] = useState('')
  const apoio = useApoio(formProjeto || filtro.projeto_id)
  const { lista, carregar, erro, setErro } = useLista(`/projetos/mudancas?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/projetos/mudancas/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/mudancas/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, () => { carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/mudancas/${form.id}` : '/projetos/mudancas', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), solicitante: form.solicitante, descricao: form.descricao, justificativa: form.justificativa, risco: form.risco || null, aprovacao_patrocinador: form.aprovacao_patrocinador || null,
    itens: form.itens.map((i: any) => ({ entregavel: i.entregavel, atividade_id: n(i.atividade_id), custo_delta: Number(i.custo_delta || 0), prazo_delta: Number(i.prazo_delta || 0) })) } }), setErro, r => { setForm(null); carregar(); abrir(r.id) })
  const a = sel?.analise
  return (
    <>
      <div className="topo"><h1>Mudança de escopo</h1>{pode('PRJ_MUDANCAS', 'incluir') && <button className="primario" onClick={() => { setFormProjeto(filtro.projeto_id); setForm({ projeto_id: filtro.projeto_id, solicitante: '', descricao: '', justificativa: '', risco: '', aprovacao_patrocinador: '', itens: [{ entregavel: '', atividade_id: '', custo_delta: '', prazo_delta: 0 }] }) }}>Nova mudança</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'EM_ANALISE', 'APROVADA', 'REPROVADA', 'CANCELADA']} /></div>
      <p className="muted">A análise de impacto recalcula orçamento, prazo e margem. Aprovada por outro usuário, com a aprovação do patrocinador registrada, atualiza o orçamento e o fim do projeto e o custo/prazo das atividades afetadas.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Projeto</th><th>Solicitante</th><th>Descrição</th><th className="num">Impacto custo</th><th className="num">Impacto prazo (dias)</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(m => <tr key={m.id} className={`clicavel${sel?.id === m.id ? ' selecionada' : ''}`} onClick={() => abrir(m.id)}><td>{m.numero}</td><td>{m.projeto}</td><td>{m.solicitante}</td><td>{m.descricao.slice(0, 60)}</td><td className="num">{brl(m.impacto_custo)}</td><td className="num">{m.impacto_prazo}</td><td><Situacao s={m.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma mudança.</div>}</div>
      {sel && <>
        <h2>Mudança {sel.numero} · {sel.projeto}{sel.aprovador && ` · aprovada por ${sel.aprovador}`}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PRJ_MUDANCAS', 'alterar') && <button onClick={() => { setFormProjeto(String(sel.projeto_id)); setForm({ ...sel, risco: sel.risco ?? '', aprovacao_patrocinador: sel.aprovacao_patrocinador ?? '', itens: sel.itens.map((i: any) => ({ entregavel: i.entregavel, atividade_id: i.atividade_id ?? '', custo_delta: i.custo_delta, prazo_delta: i.prazo_delta })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_MUDANCAS', 'submeter') && <button className="primario" onClick={() => acao('submeter')}>Submeter</button>}
          {sel.status === 'EM_ANALISE' && pode('PRJ_MUDANCAS', 'aprovar') && <button className="primario" onClick={async () => (await confirmar('Aprovar e aplicar a mudança ao projeto?')) && acao('aprovar')}>Aprovar</button>}
          {sel.status === 'EM_ANALISE' && pode('PRJ_MUDANCAS', 'reprovar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da reprovação:'); if (m) acao('reprovar', { motivo: m }) }}>Reprovar</button>}
          {['RASCUNHO', 'EM_ANALISE'].includes(sel.status) && pode('PRJ_MUDANCAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p>{sel.descricao}</p><p className="muted">Justificativa: {sel.justificativa}{sel.risco && ` · risco: ${sel.risco}`} · patrocinador: {sel.aprovacao_patrocinador ?? '(pendente)'}</p>
        {a && <>
          <h2>Análise de impacto</h2>
          <div className="cards">
            <div className="card kpi"><div className="rotulo">Orçamento</div><div className="valor">{brl(a.orcamento_atual)} → {brl(a.orcamento_novo)}</div></div>
            <div className="card kpi"><div className="rotulo">Variação</div><div className="valor">{a.variacao_orcamento_percentual === null ? '—' : `${num(a.variacao_orcamento_percentual, 1)}%`}</div></div>
            <div className="card kpi"><div className="rotulo">Fim previsto</div><div className="valor">{dataBR(a.fim_atual)} → {dataBR(a.fim_novo)}</div></div>
            <div className={`card kpi${a.margem_nova < 0 ? ' alerta' : ''}`}><div className="rotulo">Margem</div><div className="valor">{brl(a.margem_atual)} → {brl(a.margem_nova)}</div></div>
          </div>
          {a.alertas.map((x: string) => <p key={x} className="aviso">{x}</p>)}
          <div className="tabela"><table><thead><tr><th>Entregável</th><th>Atividade</th><th className="num">Custo atual</th><th className="num">Custo delta</th><th className="num">Prazo delta</th></tr></thead>
            <tbody>{a.itens.map((i: any, k: number) => <tr key={k}><td>{i.entregavel}</td><td>{i.atividade}</td><td className="num">{i.custo_atual === null ? '' : brl(i.custo_atual)}</td><td className="num">{brl(i.custo_delta)}</td><td className="num">{i.prazo_delta}</td></tr>)}</tbody></table></div>
        </>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Mudança ${form.numero}` : 'Nova mudança de escopo'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { setFormProjeto(v); setForm({ ...form, projeto_id: v }) }} /></label>
          <label className="span2">Solicitante *<input value={form.solicitante} onChange={e => setForm({ ...form, solicitante: e.target.value })} /></label>
          <label className="span4">Descrição da mudança *<textarea rows={2} value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label className="span4">Justificativa *<textarea rows={2} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
          <label className="span2">Risco<input value={form.risco} onChange={e => setForm({ ...form, risco: e.target.value })} /></label>
          <label className="span2">Aprovação do patrocinador<input placeholder="quem aprovou e onde" value={form.aprovacao_patrocinador} onChange={e => setForm({ ...form, aprovacao_patrocinador: e.target.value })} /></label>
        </div>}<h3 className="secao-form">Itens de impacto</h3>{<Grade cad={cad} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ entregavel: '', atividade_id: '', custo_delta: '', prazo_delta: 0 }}
          colunas={[{ campo: 'entregavel', rotulo: 'Entregável' }, { campo: 'atividade_id', rotulo: 'Atividade', itens: apoio.atividades, rotulo_item: rotAtv }, { campo: 'custo_delta', rotulo: 'Custo delta', tipo: 'numero' }, { campo: 'prazo_delta', rotulo: 'Prazo delta (dias)', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0241 Riscos e impedimentos --------------------------------------------------------------------------------

export function RiscosProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/projetos/riscos?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/projetos/riscos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/riscos/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, () => { carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/riscos/${form.id}` : '/projetos/riscos', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), tipo: form.tipo, titulo: form.titulo, categoria: form.categoria, probabilidade: Number(form.probabilidade), impacto: Number(form.impacto), responsavel_id: n(form.responsavel_id),
    plano_resposta: form.plano_resposta, prazo_acao: form.prazo_acao, planos: form.planos.map((p: any) => ({ acao: p.acao, responsavel_id: n(p.responsavel_id), prazo: p.prazo, evidencia: p.evidencia || null, concluido: !!p.concluido })) } }),
    setErro, r => { setForm(null); carregar(); abrir(r.id) })
  return (
    <>
      <div className="topo"><h1>Riscos e impedimentos</h1>{pode('PRJ_RISCOS', 'incluir') && <button className="primario" onClick={() => { setForm({ projeto_id: filtro.projeto_id, tipo: 'RISCO', titulo: '', categoria: 'TECNICO', probabilidade: 3, impacto: 3, responsavel_id: '', plano_resposta: '', prazo_acao: hoje(15), planos: [] }) }}>Novo risco</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ABERTO', 'EM_TRATAMENTO', 'MITIGADO', 'ENCERRADO']} />
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['RISCO', 'IMPEDIMENTO']} vazio="Todos" /></div>
      <p className="muted">Exposição = probabilidade × impacto (1 a 25); a partir do limite do parâmetro é risco alto. O tratamento exige plano de ação; mitigado só com todas as ações concluídas, cada uma com evidência.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Projeto</th><th>Tipo</th><th>Título</th><th>Categoria</th><th className="num">P</th><th className="num">I</th><th className="num">Exposição</th><th>Responsável</th><th>Prazo</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}${r.alto ? ' alerta' : ''}`} onClick={() => abrir(r.id)}><td>{r.numero}</td><td>{r.projeto}</td><td>{r.tipo}</td><td>{r.titulo}</td><td>{r.categoria}</td><td className="num">{r.probabilidade}</td><td className="num">{r.impacto}</td><td className="num">{r.exposicao}{r.alto && ' (alto)'}</td><td>{r.responsavel}</td><td>{dataBR(r.prazo_acao)}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum risco.</div>}</div>
      {sel && <>
        <h2>{sel.tipo === 'RISCO' ? 'Risco' : 'Impedimento'} {sel.numero} · {sel.titulo}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {['ABERTO', 'EM_TRATAMENTO'].includes(sel.status) && pode('PRJ_RISCOS', 'alterar') && <button onClick={() => { setForm({ ...sel, planos: sel.planos.map((p: any) => ({ acao: p.acao, responsavel_id: p.responsavel_id, prazo: p.prazo, evidencia: p.evidencia ?? '', concluido: p.concluido })) }) }}>Alterar</button>}
          {sel.status === 'ABERTO' && pode('PRJ_RISCOS', 'tratar') && <button className="primario" onClick={() => acao('tratar')}>Iniciar tratamento</button>}
          {sel.status === 'EM_TRATAMENTO' && pode('PRJ_RISCOS', 'encerrar') && <button className="primario" onClick={async () => { const m = await pedirMotivo('Como foi mitigado:'); if (m) acao('mitigar', { motivo: m }) }}>Dar como mitigado</button>}
          {['ABERTO', 'EM_TRATAMENTO'].includes(sel.status) && pode('PRJ_RISCOS', 'encerrar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do encerramento:'); if (m) acao('encerrar', { motivo: m }) }}>Encerrar</button>}
        </div>
        <p>{sel.plano_resposta}</p>
        <div className="tabela"><table><thead><tr><th>Ação</th><th>Responsável</th><th>Prazo</th><th>Evidência</th><th>Concluída</th></tr></thead>
          <tbody>{sel.planos.map((p: any) => <tr key={p.id}><td>{p.acao}</td><td>{p.responsavel}</td><td>{dataBR(p.prazo)}</td><td>{p.evidencia}</td><td>{p.concluido ? 'sim' : ''}</td></tr>)}</tbody></table>
          {sel.planos.length === 0 && <div className="vazio">Sem ações no plano.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Risco ${form.numero}` : 'Novo risco ou impedimento'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => setForm({ ...form, projeto_id: v })} /></label>
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['RISCO', 'IMPEDIMENTO']} /></label>
          <label>Categoria<Opcoes valor={form.categoria} onChange={v => setForm({ ...form, categoria: v })} opcoes={CAT_RISCO} /></label>
          <label className="span4">Risco / impedimento *<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
          <label>Probabilidade (1-5)<input type="number" min={1} max={5} value={form.probabilidade} onChange={e => setForm({ ...form, probabilidade: e.target.value })} /></label>
          <label>Impacto (1-5)<input type="number" min={1} max={5} value={form.impacto} onChange={e => setForm({ ...form, impacto: e.target.value })} /></label>
          <label>Exposição<input disabled value={Number(form.probabilidade || 0) * Number(form.impacto || 0)} /></label>
          <label>Prazo da ação<input type="date" value={form.prazo_acao} onChange={e => setForm({ ...form, prazo_acao: e.target.value })} /></label>
          <label className="span2">Responsável pela ação *<Sel itens={cad.usuarios} value={form.responsavel_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, responsavel_id: v })} /></label>
          <label className="span4">Plano de resposta *<textarea rows={2} value={form.plano_resposta} onChange={e => setForm({ ...form, plano_resposta: e.target.value })} /></label>
        </div>}<h3 className="secao-form">Planos</h3>{<Grade cad={cad} linhas={form.planos} setLinhas={l => setForm({ ...form, planos: l })} nova={{ acao: '', responsavel_id: '', prazo: form.prazo_acao, evidencia: '', concluido: false }}
          colunas={[{ campo: 'acao', rotulo: 'Ação' }, { campo: 'responsavel_id', rotulo: 'Responsável', tipo: 'usuario' }, { campo: 'prazo', rotulo: 'Prazo', tipo: 'data' }, { campo: 'evidencia', rotulo: 'Evidência' }, { campo: 'concluido', rotulo: 'Concluída', tipo: 'check' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0242 Entrega e aceite ---------------------------------------------------------------------------------------

export function EntregasProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ projeto_id: '', status: '' })
  const [formProjeto, setFormProjeto] = useState('')
  const apoio = useApoio(formProjeto || filtro.projeto_id)
  const { lista, carregar, erro, setErro } = useLista(`/projetos/entregas?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [termo, setTermo] = useState('')
  const [form, setForm] = useState<any>(null)
  const [aceite, setAceite] = useState<any>(null)
  const abrir = (id: number) => { api(`/projetos/entregas/${id}`).then(setSel).catch(e => setErro(e.message)); api(`/projetos/entregas/${id}/termo`).then((t: any) => setTermo(t.texto)).catch(() => setTermo('')) }
  const acao = (caminho: string, body?: any, depois?: () => void) => tentar(() => api(`/projetos/entregas/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, () => { depois?.(); carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/entregas/${form.id}` : '/projetos/entregas', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), atividade_id: n(form.atividade_id), entregavel: form.entregavel, versao: form.versao, data_entrega: form.data_entrega, responsavel_entrega_id: n(form.responsavel_entrega_id), aceitador: form.aceitador,
    criterio_aceite: form.criterio_aceite, termo_assinado: form.termo_assinado || null, pendencias: form.pendencias || null, checkpoints: form.checkpoints.map((c: any) => ({ criterio: c.criterio, evidencia: c.evidencia, resultado: c.resultado || 'PENDENTE' })) } }),
    setErro, r => { setForm(null); carregar(); abrir(r.id) })
  return (
    <>
      <div className="topo"><h1>Entrega e aceite</h1>{pode('PRJ_ENTREGAS', 'incluir') && <button className="primario" onClick={() => { setFormProjeto(filtro.projeto_id); setForm({ projeto_id: filtro.projeto_id, atividade_id: '', entregavel: '', versao: '1', data_entrega: hoje(), responsavel_entrega_id: '', aceitador: '', criterio_aceite: '', termo_assinado: '', pendencias: '', checkpoints: [{ criterio: '', evidencia: '', resultado: 'PENDENTE' }] }) }}>Nova entrega</button>}</div>
      <div className="filtros"><FiltroProjeto projetos={apoio.projetos} valor={filtro.projeto_id} onChange={v => setFiltro({ ...filtro, projeto_id: v })} />
        <Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'ENTREGUE', 'ACEITA', 'ACEITA_COM_RESSALVA', 'RECUSADA', 'CANCELADA']} /></div>
      <p className="muted">Registrada com evidência em todos os checkpoints, a entrega aguarda o aceite: exige termo assinado; checkpoint não conforme ou pendente só aceita com ressalva e descrição das pendências. Recusada, volta com nova versão.</p>
      {erro && !form && !aceite && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Projeto</th><th>Entregável</th><th>Versão</th><th>Entrega</th><th>Responsável</th><th>Aceitador</th><th>Aceite</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.numero}</td><td>{e.projeto}</td><td>{e.entregavel}</td><td>{e.versao}</td><td>{dataBR(e.data_entrega)}</td><td>{e.responsavel_entrega}</td><td>{e.aceitador}</td><td>{dataBR(e.data_aceite)}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma entrega.</div>}</div>
      {sel && <>
        <h2>Entrega {sel.numero} · {sel.entregavel} v{sel.versao}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {['RASCUNHO', 'RECUSADA'].includes(sel.status) && pode('PRJ_ENTREGAS', 'alterar') && <button onClick={() => { setFormProjeto(String(sel.projeto_id)); setForm({ ...sel, atividade_id: sel.atividade_id ?? '', termo_assinado: sel.termo_assinado ?? '', pendencias: sel.pendencias ?? '', checkpoints: sel.checkpoints.map((c: any) => ({ criterio: c.criterio, evidencia: c.evidencia, resultado: c.resultado })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_ENTREGAS', 'registrar') && <button className="primario" onClick={() => acao('registrar')}>Registrar entrega</button>}
          {sel.status === 'ENTREGUE' && pode('PRJ_ENTREGAS', 'aceitar') && <button className="primario" onClick={() => setAceite({ termo_assinado: sel.termo_assinado ?? '', pendencias: '', ressalvas: [], com_ressalva: false, data: hoje(), resultados: Object.fromEntries(sel.checkpoints.map((c: any) => [c.id, c.resultado === 'PENDENTE' ? 'CONFORME' : c.resultado])) })}>Registrar aceite</button>}
          {sel.status === 'ENTREGUE' && pode('PRJ_ENTREGAS', 'recusar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da recusa:'); if (m) acao('recusar', { motivo: m }) }}>Recusar</button>}
          {['RASCUNHO', 'RECUSADA'].includes(sel.status) && pode('PRJ_ENTREGAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Evidência</th><th>Resultado</th></tr></thead>
          <tbody>{sel.checkpoints.map((c: any) => <tr key={c.id}><td>{c.criterio}</td><td>{c.evidencia}</td><td><Situacao s={c.resultado} /></td></tr>)}</tbody></table></div>
        {sel.ressalvas?.length > 0 && <><h2>Ressalvas do aceite</h2><div className="tabela"><table><thead><tr><th>Ressalva</th><th>Prazo</th><th>Situação</th><th>Pós-venda</th><th></th></tr></thead>
          <tbody>{sel.ressalvas.map((r: any) => <tr key={r.id}><td>{r.descricao}</td><td>{dataBR(r.prazo)}</td><td><Situacao s={r.estado} /></td>
            <td>{r.chamado_id ? `chamado #${r.chamado_id}` : 'sem destino'}</td>
            <td className="acoes">{r.estado === 'ABERTA' && !r.chamado_id && pode('PRJ_ENTREGAS', 'aceitar') && <button className="pequeno" onClick={() => tentar(() => api(`/projetos/entregas/ressalvas/${r.id}/transferir`, { body: {} }), setErro, () => abrir(sel.id))}>Abrir chamado</button>}
              {r.estado === 'ABERTA' && pode('PRJ_ENTREGAS', 'aceitar') && <button className="pequeno" onClick={() => tentar(() => api(`/projetos/entregas/ressalvas/${r.id}/resolver`, { body: {} }), setErro, () => abrir(sel.id))}>Resolvida</button>}</td></tr>)}</tbody></table></div></>}
        {termo && <><h2>Termo de entrega</h2><pre className="card" style={{ whiteSpace: 'pre-wrap' }}>{termo}</pre></>}
        <Eventos eventos={sel.eventos} />
      </>}
      {aceite && <Modal titulo={`Aceite da entrega ${sel.numero}`} onFechar={() => setAceite(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Resultado</th></tr></thead>
          <tbody>{sel.checkpoints.map((c: any) => <tr key={c.id}><td>{c.criterio}</td><td><Opcoes valor={aceite.resultados[c.id]} onChange={v => setAceite({ ...aceite, resultados: { ...aceite.resultados, [c.id]: v } })} opcoes={['CONFORME', 'NAO_CONFORME', 'PENDENTE']} /></td></tr>)}</tbody></table></div>
        <div className="form">
          <label className="span2">Termo assinado *<input value={aceite.termo_assinado} onChange={e => setAceite({ ...aceite, termo_assinado: e.target.value })} /></label>
          <label>Data do aceite<input type="date" value={aceite.data} onChange={e => setAceite({ ...aceite, data: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={aceite.com_ressalva} onChange={e => setAceite({ ...aceite, com_ressalva: e.target.checked })} /> Com ressalva</label>
          {aceite.com_ressalva && <label className="span4">Pendências {aceite.ressalvas.length === 0 && '*'}<textarea rows={2} value={aceite.pendencias} onChange={e => setAceite({ ...aceite, pendencias: e.target.value })} /></label>}
        </div>
        {/* claude-2 — V10 pacote B2 (V10-PROJ-05): punch list; cada ressalva vira chamado no pós-venda */}
        {aceite.com_ressalva && <>
          <h3 className="secao-form">Ressalvas com prazo (viram chamado no pós-venda)</h3>
          {aceite.ressalvas.map((r: any, i: number) => <div className="form" key={i}>
            <label className="span3">Ressalva<input value={r.descricao} onChange={e => setAceite({ ...aceite, ressalvas: aceite.ressalvas.map((x: any, j: number) => j === i ? { ...x, descricao: e.target.value } : x) })} /></label>
            <label>Prazo<input type="date" value={r.prazo} onChange={e => setAceite({ ...aceite, ressalvas: aceite.ressalvas.map((x: any, j: number) => j === i ? { ...x, prazo: e.target.value } : x) })} /></label>
            <button type="button" className="pequeno" onClick={() => setAceite({ ...aceite, ressalvas: aceite.ressalvas.filter((_: any, j: number) => j !== i) })}>Remover</button></div>)}
          <button type="button" onClick={() => setAceite({ ...aceite, ressalvas: [...aceite.ressalvas, { descricao: '', prazo: hoje(15) }] })}>Adicionar ressalva</button>
        </>}
        <div className="botoes"><button onClick={() => setAceite(null)}>Cancelar</button><button className="primario" onClick={() => acao('aceitar', { termo_assinado: aceite.termo_assinado || null, pendencias: aceite.pendencias || null, com_ressalva: aceite.com_ressalva, data: aceite.data || null,
          ressalvas: aceite.com_ressalva ? aceite.ressalvas.filter((r: any) => r.descricao.trim()).map((r: any) => ({ descricao: r.descricao, prazo: r.prazo })) : [],
          resultados: Object.entries(aceite.resultados).map(([id, resultado]) => ({ id: Number(id), resultado })) }, () => setAceite(null))}>Registrar aceite</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Entrega ${form.numero}` : 'Nova entrega'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { setFormProjeto(v); setForm({ ...form, projeto_id: v, atividade_id: '' }) }} /></label>
          <label className="span2">Atividade<Sel itens={apoio.atividades} value={form.atividade_id} rotulo={rotAtv} onChange={v => setForm({ ...form, atividade_id: v })} /></label>
          <label className="span3">Entregável *<input value={form.entregavel} onChange={e => setForm({ ...form, entregavel: e.target.value })} /></label>
          <label>Versão *<input value={form.versao} onChange={e => setForm({ ...form, versao: e.target.value })} /></label>
          <label>Data da entrega<input type="date" value={form.data_entrega} onChange={e => setForm({ ...form, data_entrega: e.target.value })} /></label>
          <label className="span2">Responsável pela entrega *<Sel itens={cad.usuarios} value={form.responsavel_entrega_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, responsavel_entrega_id: v })} /></label>
          <label>Aceitador *<input value={form.aceitador} onChange={e => setForm({ ...form, aceitador: e.target.value })} /></label>
          <label className="span4">Critério de aceite *<input value={form.criterio_aceite} onChange={e => setForm({ ...form, criterio_aceite: e.target.value })} /></label>
          <label className="span2">Termo assinado<input value={form.termo_assinado} onChange={e => setForm({ ...form, termo_assinado: e.target.value })} /></label>
          <label className="span2">Pendências<input value={form.pendencias} onChange={e => setForm({ ...form, pendencias: e.target.value })} /></label>
        </div>}<h3 className="secao-form">Checkpoints</h3>{<Grade cad={cad} linhas={form.checkpoints} setLinhas={l => setForm({ ...form, checkpoints: l })} nova={{ criterio: '', evidencia: '', resultado: 'PENDENTE' }}
          colunas={[{ campo: 'criterio', rotulo: 'Critério' }, { campo: 'evidencia', rotulo: 'Evidência' }, { campo: 'resultado', rotulo: 'Resultado', opcoes: ['PENDENTE', 'CONFORME', 'NAO_CONFORME'] }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0243 Encerramento do projeto -------------------------------------------------------------------------------

export function EncerramentoProjeto() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/projetos/encerramentos${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [pend, setPend] = useState<string[] | null>(null)
  const abrir = (id: number) => api(`/projetos/encerramentos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/projetos/encerramentos/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, () => { carregar(); abrir(sel.id) })
  const salvar = () => tentar(() => api(form.id ? `/projetos/encerramentos/${form.id}` : '/projetos/encerramentos', { method: form.id ? 'PUT' : 'POST', body: {
    projeto_id: n(form.projeto_id), pendencias: form.pendencias, termo_encerramento: form.termo_encerramento, data_encerramento: form.data_encerramento, resultados_entregues: form.resultados_entregues, aprovador_id: n(form.aprovador_id),
    licoes: form.licoes.map((l: any) => ({ tema: l.tema, ocorrencia: l.ocorrencia, acao_futura: l.acao_futura })) } }), setErro, r => { setForm(null); carregar(); abrir(r.id) })
  const verPendencias = (id: string) => { if (id) api(`/projetos/projetos/${id}/pendencias`).then((r: any) => setPend(r.pendencias)).catch(() => setPend(null)); else setPend(null) }
  return (
    <>
      <div className="topo"><h1>Encerramento do projeto</h1>{pode('PRJ_ENCERRAMENTO', 'incluir') && <button className="primario" onClick={() => { setPend(null); setForm({ projeto_id: '', pendencias: '', termo_encerramento: '', data_encerramento: hoje(), resultados_entregues: '', aprovador_id: '', licoes: [{ tema: '', ocorrencia: '', acao_futura: '' }] }) }}>Novo encerramento</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RASCUNHO', 'EM_APROVACAO', 'APROVADO', 'REPROVADO']} /></div>
      <p className="muted">Receita, custo e margem finais são apurados pelos documentos do projeto. O aprovador designado (outro usuário) só aprova sem pendências: EAP, horas, despesas, consumos, medições, entregas, riscos, mudanças e custo comprometido. Aprovado, o projeto fica encerrado.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Projeto</th><th>Data</th><th className="num">Receitas</th><th className="num">Custos</th><th className="num">Margem</th><th>Aprovador</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.projeto}</td><td>{dataBR(e.data_encerramento)}</td><td className="num">{brl(e.receitas_finais)}</td><td className="num">{brl(e.custos_finais)}</td><td className="num">{brl(e.margem)}</td><td>{e.aprovador}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum encerramento.</div>}</div>
      {sel && <>
        <h2>Encerramento · {sel.projeto} · projeto <Situacao s={sel.status_projeto} />{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {['RASCUNHO', 'REPROVADO'].includes(sel.status) && pode('PRJ_ENCERRAMENTO', 'alterar') && <button onClick={() => { verPendencias(String(sel.projeto_id)); setForm({ ...sel, licoes: sel.licoes.map((l: any) => ({ tema: l.tema, ocorrencia: l.ocorrencia, acao_futura: l.acao_futura })) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PRJ_ENCERRAMENTO', 'submeter') && <button className="primario" onClick={() => acao('submeter')}>Submeter</button>}
          {sel.status === 'EM_APROVACAO' && pode('PRJ_ENCERRAMENTO', 'aprovar') && <button className="primario" onClick={async () => (await confirmar('Aprovar e encerrar o projeto?')) && acao('aprovar')}>Aprovar</button>}
          {sel.status === 'EM_APROVACAO' && pode('PRJ_ENCERRAMENTO', 'reprovar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da reprovação:'); if (m) acao('reprovar', { motivo: m }) }}>Reprovar</button>}
        </div>
        {sel.pendencias_bloqueantes.length > 0 && <div className="aviso">Pendências que impedem a aprovação: {sel.pendencias_bloqueantes.join('; ')}</div>}
        <p className="muted">Termo: {sel.termo_encerramento} · resultados: {sel.resultados_entregues} · pendências declaradas: {sel.pendencias}</p>
        <div className="tabela"><table><thead><tr><th>Tema</th><th>Ocorrência</th><th>Ação futura</th></tr></thead>
          <tbody>{sel.licoes.map((l: any) => <tr key={l.id}><td>{l.tema}</td><td>{l.ocorrencia}</td><td>{l.acao_futura}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo="Encerramento do projeto" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Projeto *<Sel itens={apoio.projetos.filter(p => ['EM_ANDAMENTO', 'SUSPENSO'].includes(p.status) || p.id === Number(form.projeto_id))} value={form.projeto_id} rotulo={rotProjeto} onChange={v => { verPendencias(v); setForm({ ...form, projeto_id: v }) }} /></label>
          <label>Data de encerramento<input type="date" value={form.data_encerramento} onChange={e => setForm({ ...form, data_encerramento: e.target.value })} /></label>
          <label className="span4">Pendências *<textarea rows={2} value={form.pendencias} onChange={e => setForm({ ...form, pendencias: e.target.value })} /></label>
          <label className="span4">Termo de encerramento *<input value={form.termo_encerramento} onChange={e => setForm({ ...form, termo_encerramento: e.target.value })} /></label>
          {pend && <p className={`span4 ${pend.length ? 'aviso' : 'muted'}`}>{pend.length ? `Pendências bloqueantes hoje: ${pend.join('; ')}` : 'Sem pendências bloqueantes.'}</p>}
        </div>}
        <h3 className="secao-form">Processo e aprovação</h3>{<div className="form">
          <label className="span4">Resultados entregues *<textarea rows={2} value={form.resultados_entregues} onChange={e => setForm({ ...form, resultados_entregues: e.target.value })} /></label>
          <label className="span2">Aprovador *<Sel itens={cad.usuarios} value={form.aprovador_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, aprovador_id: v })} /></label>
        </div>}
        <h3 className="secao-form">Lições aprendidas</h3>{<Grade cad={cad} linhas={form.licoes} setLinhas={l => setForm({ ...form, licoes: l })} nova={{ tema: '', ocorrencia: '', acao_futura: '' }}
          colunas={[{ campo: 'tema', rotulo: 'Tema' }, { campo: 'ocorrencia', rotulo: 'Ocorrência' }, { campo: 'acao_futura', rotulo: 'Ação futura' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Parâmetros e importação ----------------------------------------------------------------------------------------

export function ParametrosProjetos() {
  const { pode } = useAuth()
  const cad = useCad()
  const [p, setP] = useState<any>(null)
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [imp, setImp] = useState({ entidade: 'PROJETOS', conteudo: '', simular: true })
  const [historico, setHistorico] = useState<any[]>([])
  const [resultado, setResultado] = useState<any>(null)
  const carregarHist = () => api('/projetos/importacoes').then(setHistorico).catch(() => undefined)
  useEffect(() => { api('/projetos/parametros').then(setP).catch(e => setErro(e.message)); api('/cadastros/naturezas?ativo=true').then(setNaturezas).catch(() => undefined); carregarHist() }, [])
  const conta = (campo: string, rotulo: string) => <label className="span2">{rotulo}<Sel itens={cad.contas} value={p[campo]} rotulo={cad.rotConta} vazio="(não contabiliza)" onChange={v => setP({ ...p, [campo]: n(v) })} /></label>
  const natureza = (campo: string, rotulo: string, tipo: string) => <label className="span2">{rotulo}<Sel itens={naturezas.filter(x => x.tipo === tipo)} value={p[campo]} rotulo={x => `${x.codigo} - ${x.descricao}`} onChange={v => setP({ ...p, [campo]: n(v) })} /></label>
  return (
    <>
      <div className="topo"><h1>Parâmetros e importação de projetos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {p && <div className="card"><div className="form">
        {conta('conta_custo_id', 'Custo de projetos (débito)')}{conta('conta_mao_obra_id', 'Mão de obra apropriada (crédito)')}{conta('conta_estoque_id', 'Estoque (consumo)')}
        {conta('conta_fornecedores_id', 'Fornecedores (despesa)')}{conta('conta_clientes_id', 'Clientes (medição)')}{conta('conta_receita_id', 'Receita de medição')}
        {natureza('natureza_pagar_id', 'Natureza a pagar', 'DESPESA')}{natureza('natureza_receber_id', 'Natureza a receber', 'RECEITA')}
        <label>Prazo de faturamento (dias)<input type="number" value={p.prazo_faturamento_dias} onChange={e => setP({ ...p, prazo_faturamento_dias: e.target.value })} /></label>
        <label>Capacidade semanal (h)<input type="number" step="0.5" value={p.capacidade_semanal_horas} onChange={e => setP({ ...p, capacidade_semanal_horas: e.target.value })} /></label>
        <label>Limite de risco alto (1-25)<input type="number" value={p.limite_risco_alto} onChange={e => setP({ ...p, limite_risco_alto: e.target.value })} /></label>
        <label>Taxa hora padrão (R$)<input type="number" step="0.01" value={p.taxa_hora_padrao} onChange={e => setP({ ...p, taxa_hora_padrao: e.target.value })} /></label>
        <label className="check span4"><input type="checkbox" checked={p.permite_estouro_orcamento} onChange={e => setP({ ...p, permite_estouro_orcamento: e.target.checked })} /> Permite comprometer além do orçamento</label>
      </div>{pode('PRJ_PARAMETROS', 'alterar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/projetos/parametros', { method: 'PUT', body: { ...p, prazo_faturamento_dias: Number(p.prazo_faturamento_dias), capacidade_semanal_horas: Number(p.capacidade_semanal_horas), limite_risco_alto: Number(p.limite_risco_alto), taxa_hora_padrao: Number(p.taxa_hora_padrao) } }), setErro, setP)}>Salvar parâmetros</button></div>}</div>}
      {pode('PRJ_IMPORTACAO', 'consultar') && <>
        <h2>Importação de projetos e EAP</h2>
        <p className="muted">CSV com cabeçalho (separador ; ou ,). Projetos: codigo, nome, tipo_projeto, patrocinador, gerente_email, objetivo, data_inicio, fim_previsto, orcamento e opcionais. Atividades: projeto, codigo, descricao, entregavel, pai, marco, esforço, custo, datas e antecessoras ("A1:FS:0|A2:SS:2"). Cada linha passa pelas regras da tela; a simulação desfaz tudo.</p>
        <div className="card"><div className="form">
          <label>Entidade<Opcoes valor={imp.entidade} onChange={v => setImp({ ...imp, entidade: v })} opcoes={['PROJETOS', 'ATIVIDADES']} /></label>
          <label className="check"><input type="checkbox" checked={imp.simular} onChange={e => setImp({ ...imp, simular: e.target.checked })} /> Só simular</label>
          <label className="span4">Conteúdo CSV<textarea rows={6} value={imp.conteudo} onChange={e => setImp({ ...imp, conteudo: e.target.value })} /></label>
        </div>{pode('PRJ_IMPORTACAO', 'executar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/projetos/importacoes', { body: imp }), setErro, r => { setResultado(r); carregarHist() })}>{imp.simular ? 'Simular' : 'Importar'}</button></div>}</div>
        {resultado && <div className="tabela"><table><thead><tr><th>Linha</th><th>Código</th><th>Situação</th><th>Erro</th></tr></thead>
          <tbody>{resultado.resultado.map((r: any) => <tr key={r.linha} className={r.erro ? 'alerta' : ''}><td>{r.linha}</td><td>{r.chave}</td><td><Situacao s={r.situacao} /></td><td>{r.erro}</td></tr>)}</tbody></table></div>}
        <div className="tabela"><table><thead><tr><th>Quando</th><th>Entidade</th><th>Arquivo</th><th>Simulação</th><th className="num">Linhas</th><th className="num">Criadas</th><th className="num">Rejeitadas</th><th>Usuário</th></tr></thead>
          <tbody>{historico.map(h => <tr key={h.id}><td>{dataBR(h.data_hora)} {String(h.data_hora).slice(11, 16)}</td><td>{h.entidade}</td><td>{h.arquivo}</td><td>{h.simulacao ? 'sim' : ''}</td><td className="num">{h.linhas}</td><td className="num">{h.criadas}</td><td className="num">{h.rejeitadas}</td><td>{h.usuario}</td></tr>)}</tbody></table></div>
      </>}
    </>
  )
}
