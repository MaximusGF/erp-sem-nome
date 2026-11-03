// Qualidade e conformidade (claude-2) — Atlas ERP-0258 a ERP-0268
import { useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Abas, Eventos, Grade, Sel, Situacao, n, pedirMotivo, tentar, useCad, useLista } from './estoque_wms'
import { confirmar, pedirTexto } from '../components/Dialogo'

const SEVERIDADES = ['BAIXA', 'MEDIA', 'ALTA', 'CRITICA']
const ORIGENS_NC = ['INTERNA', 'RECEBIMENTO', 'ESTOQUE', 'PROCESSO', 'PRODUTO_FINAL', 'CLIENTE', 'AUDITORIA', 'FORNECEDOR']
const DISPOSICOES = ['RETRABALHO', 'USO_COMO_ESTA', 'SUCATA', 'DEVOLUCAO', 'REJEICAO']

const qs = (f: Record<string, string>) => new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString()

function Lista({ rotulo, valor, onChange, opcoes, vazio = 'Todas' }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: string[]; vazio?: string }) {
  return <label>{rotulo}<select value={valor} onChange={e => onChange(e.target.value)}><option value="">{vazio}</option>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select></label>
}

function Opcoes({ valor, onChange, opcoes }: { valor: string; onChange: (v: string) => void; opcoes: string[] }) {
  return <select value={valor} onChange={e => onChange(e.target.value)}>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select>
}

function useLotes() {
  const [lotes, setLotes] = useState<any[]>([])
  useEffect(() => { api('/estoque/lotes').then(setLotes).catch(() => undefined) }, [])
  return lotes
}

// ---- Painel -------------------------------------------------------------------------------------

export function PainelQualidade() {
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api('/qualidade/painel').then(setD).catch(e => setErro(e.message)) }, [])
  const kpi = (rotulo: string, valor: any, alerta = false) => <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{rotulo}</div><div className="valor">{valor}</div></div>
  return (
    <>
      <div className="topo"><h1>Painel da qualidade</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {d && <>
        <div className="cards">
          {kpi('NC abertas', d.nc_abertas_total, d.nc_abertas.CRITICA > 0)}
          {kpi('NC críticas', d.nc_abertas.CRITICA, d.nc_abertas.CRITICA > 0)}
          {kpi('CAPA em andamento', d.capas_em_andamento)}
          {kpi('CAPA vencidas', d.capas_vencidas, d.capas_vencidas > 0)}
          {kpi('Quarentenas retidas', d.quarentenas_retidas, d.quarentenas_retidas > 0)}
          {kpi('Inspeções em aberto', d.inspecoes_em_aberto)}
          {kpi('Inspeções de recebimento', d.inspecoes_recebimento_em_aberto)}
          {kpi('Reclamações abertas', d.reclamacoes_abertas)}
          {kpi('Reclamações atrasadas', d.reclamacoes_atrasadas, d.reclamacoes_atrasadas > 0)}
          {kpi('Instrumentos vencidos', d.instrumentos_vencidos, d.instrumentos_vencidos > 0)}
          {kpi('Instrumentos vencendo (30 dias)', d.instrumentos_vencendo_30d)}
          {kpi('Fornecedores homologados', d.fornecedores_homologados)}
          {kpi('Auditorias planejadas', d.auditorias_planejadas)}
          {kpi('Custo da não qualidade (mês)', brl(d.custo_nao_qualidade_mes))}
        </div>
        <h2>NC abertas por severidade</h2>
        <div className="tabela"><table><thead><tr>{SEVERIDADES.map(s => <th key={s} className="num">{s}</th>)}</tr></thead>
          <tbody><tr>{SEVERIDADES.map(s => <td key={s} className="num">{d.nc_abertas[s]}</td>)}</tr></tbody></table></div>
      </>}
    </>
  )
}

// ---- ERP-0258 Plano de controle -------------------------------------------------------------------

export function PlanosControle() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ status: '', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/planos?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/qualidade/planos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string) => tentar(() => api(`/qualidade/planos/${sel.id}/${caminho}`, { body: {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/planos/${form.id}` : '/qualidade/planos', { method: form.id ? 'PUT' : 'POST', body: {
    ...form, produto_id: n(form.produto_id), tamanho_amostra: Number(form.tamanho_amostra), processo_origem: form.processo_origem || null, norma_aplicavel: form.norma_aplicavel || null,
    parametros: form.parametros.map((p: any) => ({ variavel: p.variavel, unidade: p.unidade, nominal: n(p.nominal), limite_inferior: n(p.limite_inferior), limite_superior: n(p.limite_superior) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Plano de controle da qualidade</h1>{pode('QUA_PLANOS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ codigo: '', descricao: '', tipo: 'PROCESSO', produto_id: '', processo_origem: '', norma_aplicavel: '', etapa_inspecao: '', caracteristica: '', metodo_ensaio: 'DIMENSIONAL', tamanho_amostra: 5, criterio_aceite: '', frequencia: 'POR_LOTE', parametros: [{ variavel: '', unidade: '', nominal: '', limite_inferior: '', limite_superior: '' }] }) }}>Novo plano</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'VIGENTE', 'OBSOLETO']} />
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['RECEBIMENTO', 'PROCESSO', 'FINAL', 'ESTOQUE']} vazio="Todos" /></div>
      <p className="muted">O plano nasce em rascunho e só vale depois de aprovado por outro usuário. Plano vigente não se altera: a revisão cria a versão seguinte e torna a anterior obsoleta ao ser aprovada.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Versão</th><th>Descrição</th><th>Tipo</th><th>Produto/processo</th><th>Etapa</th><th>Método</th><th>Frequência</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${sel?.id === p.id ? ' selecionada' : ''}`} onClick={() => abrir(p.id)}><td>{p.codigo}</td><td>v{p.versao}</td><td>{p.descricao}</td><td>{p.tipo}</td><td>{p.produto ?? p.processo_origem}</td><td>{p.etapa_inspecao}</td><td>{p.metodo_ensaio}</td><td>{p.frequencia.replace(/_/g, ' ')}</td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum plano.</div>}</div>
      {sel && <>
        <h2>Plano {sel.codigo} v{sel.versao} · {sel.caracteristica}{sel.aprovado_por_nome && ` · aprovado por ${sel.aprovado_por_nome}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('QUA_PLANOS', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, produto_id: sel.produto_id ?? '', processo_origem: sel.processo_origem ?? '', norma_aplicavel: sel.norma_aplicavel ?? '' }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('QUA_PLANOS', 'aprovar') && <button className="primario" onClick={async () => (await confirmar('Aprovar o plano (passa a valer)?')) && acao('aprovar')}>Aprovar</button>}
          {sel.status === 'VIGENTE' && pode('QUA_PLANOS', 'revisar') && <button onClick={async () => (await confirmar('Criar a revisão do plano?')) && acao('revisar')}>Criar revisão</button>}
        </div>
        <p className="muted">Critério de aceite: {sel.criterio_aceite} · amostra {sel.tamanho_amostra}{sel.norma_aplicavel && ` · norma ${sel.norma_aplicavel}`} · versões: {sel.versoes.map((v: any) => `v${v.versao} ${v.status.toLowerCase()}`).join(', ')}</p>
        <div className="tabela"><table><thead><tr><th>Variável</th><th>Unidade</th><th className="num">Nominal</th><th className="num">Limite inferior</th><th className="num">Limite superior</th></tr></thead>
          <tbody>{sel.parametros.map((p: any) => <tr key={p.id}><td>{p.variavel}</td><td>{p.unidade}</td><td className="num">{p.nominal ?? ''}</td><td className="num">{p.limite_inferior ?? ''}</td><td className="num">{p.limite_superior ?? ''}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Plano ${form.codigo} v${form.versao}` : 'Novo plano de controle'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['par', 'Parâmetros']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label>Código *<input value={form.codigo} disabled={!!form.id} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span2">Descrição *<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['RECEBIMENTO', 'PROCESSO', 'FINAL', 'ESTOQUE']} /></label>
          <label className="span2">Produto<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} vazio="(processo)" onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label className="span2">Processo de origem<input value={form.processo_origem} onChange={e => setForm({ ...form, processo_origem: e.target.value })} /></label>
          <label className="span2">Norma aplicável<input value={form.norma_aplicavel} onChange={e => setForm({ ...form, norma_aplicavel: e.target.value })} /></label>
          <label className="span2">Etapa de inspeção *<input value={form.etapa_inspecao} onChange={e => setForm({ ...form, etapa_inspecao: e.target.value })} /></label>
          <label className="span2">Característica *<input value={form.caracteristica} onChange={e => setForm({ ...form, caracteristica: e.target.value })} /></label>
          <label>Método de ensaio<Opcoes valor={form.metodo_ensaio} onChange={v => setForm({ ...form, metodo_ensaio: v })} opcoes={['VISUAL', 'DIMENSIONAL', 'FUNCIONAL', 'LABORATORIAL', 'DESTRUTIVO']} /></label>
          <label>Tamanho da amostra<input type="number" min={1} value={form.tamanho_amostra} onChange={e => setForm({ ...form, tamanho_amostra: e.target.value })} /></label>
          <label>Frequência<Opcoes valor={form.frequencia} onChange={v => setForm({ ...form, frequencia: v })} opcoes={['POR_LOTE', 'POR_PECA', 'TURNO', 'DIARIA', 'SEMANAL', 'MENSAL']} /></label>
          <label className="span4">Critério de aceite *<input value={form.criterio_aceite} onChange={e => setForm({ ...form, criterio_aceite: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.parametros} setLinhas={l => setForm({ ...form, parametros: l })} nova={{ variavel: '', unidade: '', nominal: '', limite_inferior: '', limite_superior: '' }}
          colunas={[{ campo: 'variavel', rotulo: 'Variável' }, { campo: 'unidade', rotulo: 'Unidade' }, { campo: 'nominal', rotulo: 'Nominal', tipo: 'numero' }, { campo: 'limite_inferior', rotulo: 'Limite inferior', tipo: 'numero' }, { campo: 'limite_superior', rotulo: 'Limite superior', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0259 Inspeção de recebimento ----------------------------------------------------------------

export function InspecaoRecebimento() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/recebimento${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [nc, setNc] = useState<any>(null)
  const abrir = (id: number) => api(`/qualidade/recebimento/${id}`).then(setSel).catch(e => setErro(e.message))
  return (
    <>
      <div className="topo"><h1>Inspeção de recebimento</h1></div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['PENDENTE', 'EM_ANALISE', 'LIBERADA', 'LIBERADA_COM_DESVIO', 'REJEITADA']} /></div>
      <p className="muted">Mesma inspeção da quarentena de recebimento do estoque, vista pelo pedido, recebimento e fornecedor. Medição e decisão (liberar, liberar com desvio, rejeitar) ficam em Estoque → Qualidade de recebimento; aqui se abre a não conformidade do lote reprovado.</p>
      {erro && !nc && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Pedido</th><th>Recebimento</th><th>NF</th><th>Fornecedor</th><th>SKU</th><th>Lote</th><th className="num">Recebida</th><th className="num">Inspecionada</th><th className="num">Defeitos</th><th>NC</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrir(i.id)}><td>{i.numero}</td><td>{i.pedido_compra}</td><td>{i.recebimento}</td><td>{i.nota_fiscal}</td><td>{i.fornecedor}</td><td>{i.sku}</td><td>{i.lote}</td>
          <td className="num">{num(i.quantidade_recebida, 2)}</td><td className="num">{num(i.quantidade_inspecionada, 2)}</td><td className="num">{i.defeitos}</td><td>{i.nc_numero ?? ''}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma inspeção de recebimento.</div>}</div>
      {sel && <>
        <h2>Inspeção {sel.numero} · lote {sel.lote} <Situacao s={sel.lote_status} />{sel.plano && ` · ${sel.plano}`}{sel.inspetor && ` · ${sel.inspetor}`}</h2>
        <div className="botoes">
          {!sel.nc_id && pode('QUA_NC', 'incluir') && <button className="primario" onClick={() => setNc({ severidade: 'MEDIA', descricao: '', responsavel_id: '', custo: 0 })}>Abrir não conformidade</button>}
          {sel.nc_id && <span className="muted">NC {sel.nc_numero} <Situacao s={sel.nc_status} /></span>}
        </div>
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Tolerância</th><th className="num">Valor observado</th><th>Conforme</th></tr></thead>
          <tbody>{sel.criterios.map((c: any) => <tr key={c.id}><td>{c.item}</td><td>{c.minimo ?? '—'} a {c.maximo ?? '—'}</td><td className="num">{c.valor_observado ?? ''}</td><td>{c.conforme === null ? '' : <Situacao s={c.conforme ? 'CONFORME' : 'NAO_CONFORME'} />}</td></tr>)}</tbody></table>
          {sel.criterios.length === 0 && <div className="vazio">Sem medições registradas.</div>}</div>
      </>}
      {nc && <Modal estreito titulo={`Não conformidade do lote ${sel.lote}`} onFechar={() => setNc(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Severidade<Opcoes valor={nc.severidade} onChange={v => setNc({ ...nc, severidade: v })} opcoes={SEVERIDADES} /></label>
          <label className="span2">Responsável<Sel itens={cad.usuarios} value={nc.responsavel_id} rotulo={u => u.nome} vazio="(eu)" onChange={v => setNc({ ...nc, responsavel_id: v })} /></label>
          <label className="span4">Descrição<textarea rows={3} placeholder="gerada pela inspeção se vazia" value={nc.descricao} onChange={e => setNc({ ...nc, descricao: e.target.value })} /></label>
          <label className="span2">Custo<input type="number" step="0.01" value={nc.custo} onChange={e => setNc({ ...nc, custo: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setNc(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/qualidade/recebimento/${sel.id}/nao-conformidade`, { body: { severidade: nc.severidade, descricao: nc.descricao || null, responsavel_id: n(nc.responsavel_id), custo: Number(nc.custo || 0) } }), setErro, () => { setNc(null); abrir(sel.id); carregar() })}>Abrir NC</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0260 Inspeção em estoque ---------------------------------------------------------------------

export function InspecoesEstoque() {
  const { pode } = useAuth()
  const cad = useCad()
  const lotes = useLotes()
  const [filtro, setFiltro] = useState({ status: 'ABERTA,EM_INSPECAO', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/inspecoes?${qs(filtro)}`)
  const [planos, setPlanos] = useState<any[]>([])
  const [instrumentos, setInstrumentos] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [amostras, setAmostras] = useState<any[] | null>(null)
  const [concluir, setConcluir] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => {
    api('/qualidade/planos?status=VIGENTE').then(setPlanos).catch(() => undefined)
    api('/qualidade/instrumentos?situacao=ATIVO').then(setInstrumentos).catch(() => undefined)
  }, [])
  const abrir = (id: number) => api(`/qualidade/inspecoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any, depois?: () => void) => tentar(() => api(`/qualidade/inspecoes/${sel.id}/${caminho}`, { body }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/inspecoes/${form.id}` : '/qualidade/inspecoes', { method: form.id ? 'PUT' : 'POST', body: {
    ...form, plano_id: n(form.plano_id), produto_id: n(form.produto_id), local_id: n(form.local_id), lote_id: n(form.lote_id), instrumento_id: n(form.instrumento_id), inspetor_id: n(form.inspetor_id),
    tamanho_amostra: n(form.tamanho_amostra), localizacao: form.localizacao || null, ordem_ref: form.ordem_ref || null, etapa: form.etapa || null, plano_amostragem: form.plano_amostragem || null } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const editar = (x: any) => ({ tipo: x.tipo, plano_id: x.plano_id ?? '', produto_id: x.produto_id ?? '', local_id: x.local_id ?? '', localizacao: x.localizacao ?? '', lote_id: x.lote_id ?? '', ordem_ref: x.ordem_ref ?? '', etapa: x.etapa ?? '', motivo: x.motivo, plano_amostragem: x.plano_amostragem ?? '', tamanho_amostra: x.tamanho_amostra ?? '', instrumento_id: x.instrumento_id ?? '', inspetor_id: x.inspetor_id ?? '', bloquear_lote: x.bloquear_lote, id: x.id, numero: x.numero })
  return (
    <>
      <div className="topo"><h1>Inspeção em estoque</h1>{pode('QUA_INSPECOES', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ tipo: 'ESTOQUE', plano_id: '', produto_id: '', local_id: cad.locais[0]?.id ?? '', localizacao: '', lote_id: '', ordem_ref: '', etapa: '', motivo: 'ROTINA', plano_amostragem: '', tamanho_amostra: '', instrumento_id: '', inspetor_id: '', bloquear_lote: true }) }}>Nova inspeção</button>}</div>
      <div className="filtros"><label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="ABERTA,EM_INSPECAO">Em aberto</option><option value="">Todas</option>{['APROVADA', 'REPROVADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label>
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['ESTOQUE', 'PROCESSO', 'FINAL']} vazio="Todos" /></div>
      <p className="muted">Ao iniciar, o lote é bloqueado pelo estoque (sai do disponível). Aprovada, o lote volta; reprovada, abre a não conformidade e a quarentena do lote. Amostra fora dos limites do plano é marcada não conforme.</p>
      {erro && !form && !amostras && !concluir && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>Produto</th><th>Local</th><th>Lote</th><th>Validade</th><th>Motivo</th><th>Plano</th><th>Inspetor</th><th className="num">Amostras</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrir(i.id)}><td>{i.numero}</td><td>{i.tipo}</td><td>{i.produto}</td><td>{i.local}{i.localizacao && ` · ${i.localizacao}`}</td><td>{i.lote} <Situacao s={i.lote_status} /></td><td>{dataBR(i.validade)}</td><td>{i.motivo}</td><td>{i.plano}</td><td>{i.inspetor}</td><td className="num">{i.amostras.length}/{i.tamanho_amostra}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma inspeção.</div>}</div>
      {sel && <>
        <h2>Inspeção {sel.numero} · {sel.produto}{sel.resultado && ` · ${sel.resultado}`}</h2>
        <div className="botoes">
          {sel.status === 'ABERTA' && pode('QUA_INSPECOES', 'alterar') && <button onClick={() => { setAba('id'); setForm(editar(sel)) }}>Alterar</button>}
          {sel.status === 'ABERTA' && pode('QUA_INSPECOES', 'inspecionar') && <button className="primario" onClick={async () => (await confirmar(sel.bloquear_lote && sel.lote_id ? 'Iniciar a inspeção e bloquear o lote?' : 'Iniciar a inspeção?')) && acao('iniciar', {})}>Iniciar</button>}
          {sel.status === 'EM_INSPECAO' && pode('QUA_INSPECOES', 'inspecionar') && <button onClick={() => setAmostras([{ codigo_amostra: `A${sel.amostras.length + 1}`, parametro: sel.parametros_plano[0]?.variavel ?? '', medida: '', observacao: '', status: '' }])}>Registrar amostras</button>}
          {sel.status === 'EM_INSPECAO' && pode('QUA_INSPECOES', 'concluir') && <button className="primario" onClick={() => setConcluir({ resultado: '', severidade: 'MEDIA' })}>Concluir</button>}
          {['ABERTA', 'EM_INSPECAO'].includes(sel.status) && pode('QUA_INSPECOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        {sel.nao_conformidade_id && <p className="aviso">Reprovada: não conformidade aberta (id {sel.nao_conformidade_id}) e lote em quarentena. Trate em Qualidade → Não conformidades.</p>}
        {sel.parametros_plano.length > 0 && <p className="muted">Limites do plano: {sel.parametros_plano.map((p: any) => `${p.variavel} ${p.limite_inferior ?? '—'} a ${p.limite_superior ?? '—'} ${p.unidade}`).join('; ')}</p>}
        <div className="tabela"><table><thead><tr><th>Amostra</th><th>Parâmetro</th><th className="num">Medida</th><th>Observação</th><th>Status</th></tr></thead>
          <tbody>{sel.amostras.map((a: any) => <tr key={a.id}><td>{a.codigo_amostra}</td><td>{a.parametro}</td><td className="num">{a.medida ?? ''}</td><td>{a.observacao}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
          {sel.amostras.length === 0 && <div className="vazio">Nenhuma amostra.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {amostras && <Modal largo titulo={`Amostras da inspeção ${sel.numero}`} onFechar={() => setAmostras(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Grade cad={cad} linhas={amostras} setLinhas={setAmostras} nova={{ codigo_amostra: '', parametro: '', medida: '', observacao: '', status: '' }}
          colunas={[{ campo: 'codigo_amostra', rotulo: 'Código amostra' }, { campo: 'parametro', rotulo: 'Parâmetro' }, { campo: 'medida', rotulo: 'Medida', tipo: 'numero' }, { campo: 'observacao', rotulo: 'Observação' }, { campo: 'status', rotulo: 'Status', opcoes: ['', 'CONFORME', 'NAO_CONFORME'] }]} />
        <p className="muted">Status em branco é calculado pelos limites do plano.</p>
        <div className="botoes"><button onClick={() => setAmostras(null)}>Cancelar</button><button className="primario" onClick={() => acao('amostras', { amostras: amostras.map(a => ({ codigo_amostra: a.codigo_amostra, parametro: a.parametro || null, medida: n(a.medida), observacao: a.observacao || null, status: a.status || null })) }, () => setAmostras(null))}>Registrar</button></div>
      </Modal>}
      {concluir && <Modal estreito titulo={`Concluir inspeção ${sel.numero}`} onFechar={() => setConcluir(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Resultado<textarea rows={3} value={concluir.resultado} onChange={e => setConcluir({ ...concluir, resultado: e.target.value })} /></label>
          <label className="span2">Severidade da NC (se reprovar)<Opcoes valor={concluir.severidade} onChange={v => setConcluir({ ...concluir, severidade: v })} opcoes={SEVERIDADES} /></label></div>
        <div className="botoes"><button onClick={() => setConcluir(null)}>Cancelar</button><button className="primario" onClick={() => acao('concluir', { resultado: concluir.resultado || null, severidade: concluir.severidade }, () => setConcluir(null))}>Concluir</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Inspeção ${form.numero}` : 'Nova inspeção'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['proc', 'Processo e aprovação']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['ESTOQUE', 'PROCESSO', 'FINAL']} /></label>
          <label className="span3">Plano de controle<Sel itens={planos} value={form.plano_id} rotulo={p => `${p.codigo} v${p.versao} - ${p.descricao}`} vazio="(sem plano)" onChange={v => setForm({ ...form, plano_id: v })} /></label>
          <label className="span2">Produto *<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v, lote_id: '' })} /></label>
          <label className="span2">Depósito<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label className="span2">Localização<input value={form.localizacao} onChange={e => setForm({ ...form, localizacao: e.target.value })} /></label>
          <label className="span2">Lote<Sel itens={lotes.filter(l => !form.produto_id || l.produto_id === Number(form.produto_id))} value={form.lote_id} rotulo={l => `${l.numero}${l.data_validade ? ' · ' + dataBR(l.data_validade) : ''}`} onChange={v => setForm({ ...form, lote_id: v })} /></label>
          {form.tipo !== 'ESTOQUE' && <><label className="span2">Ordem / referência<input value={form.ordem_ref} onChange={e => setForm({ ...form, ordem_ref: e.target.value })} /></label>
            <label className="span2">Etapa<input value={form.etapa} onChange={e => setForm({ ...form, etapa: e.target.value })} /></label></>}
          <label className="span3">Plano de amostragem<input placeholder="pelo plano de controle" value={form.plano_amostragem} onChange={e => setForm({ ...form, plano_amostragem: e.target.value })} /></label>
          <label>Tamanho da amostra<input type="number" min={1} placeholder="pelo plano" value={form.tamanho_amostra} onChange={e => setForm({ ...form, tamanho_amostra: e.target.value })} /></label>
          <label className="span2">Instrumento<Sel itens={instrumentos} value={form.instrumento_id} rotulo={i => `${i.codigo} - ${i.descricao}`} onChange={v => setForm({ ...form, instrumento_id: v })} /></label>
          <label className="span2">Inspetor<Sel itens={cad.usuarios} value={form.inspetor_id} rotulo={u => u.nome} vazio="(eu)" onChange={v => setForm({ ...form, inspetor_id: v })} /></label>
        </div> : <div className="form">
          <label className="span2">Motivo da inspeção<Opcoes valor={form.motivo} onChange={v => setForm({ ...form, motivo: v })} opcoes={['ROTINA', 'PERIODICA', 'VALIDADE', 'SUSPEITA', 'RECLAMACAO', 'AUDITORIA', 'DEVOLUCAO']} /></label>
          <label className="check span2"><input type="checkbox" checked={form.bloquear_lote} onChange={e => setForm({ ...form, bloquear_lote: e.target.checked })} /> Bloquear o lote durante a inspeção</label>
        </div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0261 Não conformidades --------------------------------------------------------------------------

export function NaoConformidades() {
  const { pode } = useAuth()
  const cad = useCad()
  const lotes = useLotes()
  const [filtro, setFiltro] = useState({ status: 'ABERTA,EM_ANALISE,EM_TRATAMENTO', origem: '', severidade: '' })
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/nao-conformidades?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [encerrar, setEncerrar] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/qualidade/nao-conformidades/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any, depois?: () => void) => tentar(() => api(`/qualidade/nao-conformidades/${sel.id}/${caminho}`, { body }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/nao-conformidades/${form.id}` : '/qualidade/nao-conformidades', { method: form.id ? 'PUT' : 'POST', body: {
    ...form, data: form.data || null, produto_id: n(form.produto_id), lote_id: n(form.lote_id), responsavel_id: n(form.responsavel_id), fornecedor_id: n(form.fornecedor_id), cliente_id: n(form.cliente_id),
    quantidade: Number(form.quantidade || 0), custo: Number(form.custo || 0), servico_afetado: form.servico_afetado || null, causa_provavel: form.causa_provavel || null,
    evidencias: form.evidencias.map((e: any) => ({ arquivo: e.arquivo, tipo: e.tipo, coletado_em: e.coletado_em, descricao: e.descricao || null })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const editar = (x: any) => ({ id: x.id, numero: x.numero, origem: x.origem, data: x.data, descricao: x.descricao, severidade: x.severidade, produto_id: x.produto_id ?? '', lote_id: x.lote_id ?? '', servico_afetado: x.servico_afetado ?? '', quantidade: x.quantidade,
    responsavel_id: x.responsavel_id, fornecedor_id: x.fornecedor_id ?? '', cliente_id: x.cliente_id ?? '', bloqueio_estoque: x.bloqueio_estoque, causa_provavel: x.causa_provavel ?? '', custo: x.custo,
    evidencias: x.evidencias.map((e: any) => ({ arquivo: e.arquivo, tipo: e.tipo, coletado_em: e.coletado_em, descricao: e.descricao ?? '' })) })
  return (
    <>
      <div className="topo"><h1>Não conformidades</h1>{pode('QUA_NC', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ origem: 'INTERNA', data: hoje(), descricao: '', severidade: 'MEDIA', produto_id: '', lote_id: '', servico_afetado: '', quantidade: 0, responsavel_id: '', fornecedor_id: '', cliente_id: '', bloqueio_estoque: false, causa_provavel: '', custo: 0, evidencias: [] }) }}>Nova NC</button>}</div>
      <div className="filtros"><label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="ABERTA,EM_ANALISE,EM_TRATAMENTO">Em aberto</option><option value="">Todas</option>{['ENCERRADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label>
        <Lista rotulo="Origem" valor={filtro.origem} onChange={v => setFiltro({ ...filtro, origem: v })} opcoes={ORIGENS_NC} />
        <Lista rotulo="Severidade" valor={filtro.severidade} onChange={v => setFiltro({ ...filtro, severidade: v })} opcoes={SEVERIDADES} /></div>
      <p className="muted">NC crítica de lote exige bloqueio do estoque (abre a quarentena). O encerramento exige análise, evidência, CAPA eficaz quando a severidade é alta ou crítica e a quarentena decidida.</p>
      {erro && !form && !encerrar && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Origem</th><th>Descrição</th><th>Severidade</th><th>Produto / serviço</th><th>Lote</th><th>Responsável</th><th>Quarentena</th><th className="num">Custo</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(x => <tr key={x.id} className={`clicavel${sel?.id === x.id ? ' selecionada' : ''}`} onClick={() => abrir(x.id)}><td>{x.numero}</td><td>{dataBR(x.data)}</td><td>{x.origem}</td><td>{x.descricao.slice(0, 60)}</td><td><Situacao s={x.severidade} /></td><td>{x.produto ?? x.servico_afetado}</td><td>{x.lote}</td><td>{x.responsavel}</td><td>{x.quarentena_numero ? <>{x.quarentena_numero} <Situacao s={x.quarentena_status} /></> : ''}</td><td className="num">{brl(x.custo)}</td><td><Situacao s={x.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma não conformidade.</div>}</div>
      {sel && <>
        <h2>NC {sel.numero} · {sel.origem}{sel.fornecedor && ` · ${sel.fornecedor}`}{sel.cliente && ` · ${sel.cliente}`}{sel.disposicao && ` · ${sel.disposicao.replace(/_/g, ' ')}`}</h2>
        <div className="botoes">
          {['ABERTA', 'EM_ANALISE', 'EM_TRATAMENTO'].includes(sel.status) && pode('QUA_NC', 'alterar') && <button onClick={() => { setAba('id'); setForm(editar(sel)) }}>Alterar</button>}
          {sel.status === 'ABERTA' && pode('QUA_NC', 'analisar') && <button onClick={async () => { const c = await pedirTexto('Causa provável:', sel.causa_provavel ?? ''); if (c && c.trim()) acao('analisar', { causa_provavel: c.trim() }) }}>Analisar</button>}
          {['EM_ANALISE', 'EM_TRATAMENTO'].includes(sel.status) && pode('QUA_NC', 'encerrar') && <button className="primario" onClick={() => setEncerrar({ disposicao: 'RETRABALHO', custo: '' })}>Encerrar</button>}
          {['ABERTA', 'EM_ANALISE', 'EM_TRATAMENTO'].includes(sel.status) && pode('QUA_NC', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p>{sel.descricao}</p>
        {sel.causa_provavel && <p className="muted">Causa provável: {sel.causa_provavel}</p>}
        <h2>CAPA</h2>
        <div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>Eficaz</th><th>Situação</th></tr></thead>
          <tbody>{sel.capas.map((c: any) => <tr key={c.id}><td>{c.numero}</td><td>{c.tipo}</td><td>{c.eficaz === null ? '' : c.eficaz ? 'sim' : 'não'}</td><td><Situacao s={c.status} /></td></tr>)}</tbody></table>
          {sel.capas.length === 0 && <div className="vazio">Sem ação corretiva. Abra em Qualidade → CAPA.</div>}</div>
        <h2>Evidências</h2>
        <div className="tabela"><table><thead><tr><th>Arquivo</th><th>Tipo</th><th>Coletado em</th><th>Descrição</th></tr></thead>
          <tbody>{sel.evidencias.map((e: any) => <tr key={e.id}><td>{e.arquivo}</td><td>{e.tipo}</td><td>{dataBR(e.coletado_em)}</td><td>{e.descricao}</td></tr>)}</tbody></table>
          {sel.evidencias.length === 0 && <div className="vazio">Sem evidências.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {encerrar && <Modal estreito titulo={`Encerrar NC ${sel.numero}`} onFechar={() => setEncerrar(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span2">Disposição<Opcoes valor={encerrar.disposicao} onChange={v => setEncerrar({ ...encerrar, disposicao: v })} opcoes={DISPOSICOES} /></label>
          <label className="span2">Custo final<input type="number" step="0.01" placeholder="mantém o atual" value={encerrar.custo} onChange={e => setEncerrar({ ...encerrar, custo: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setEncerrar(null)}>Cancelar</button><button className="primario" onClick={() => acao('encerrar', { disposicao: encerrar.disposicao, custo: n(encerrar.custo) }, () => setEncerrar(null))}>Encerrar</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `NC ${form.numero}` : 'Nova não conformidade'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['ev', 'Evidências']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label>Origem<Opcoes valor={form.origem} onChange={v => setForm({ ...form, origem: v })} opcoes={ORIGENS_NC} /></label>
          <label>Data<input type="date" value={form.data ?? ''} onChange={e => setForm({ ...form, data: e.target.value })} /></label>
          <label>Severidade<Opcoes valor={form.severidade} onChange={v => setForm({ ...form, severidade: v })} opcoes={SEVERIDADES} /></label>
          <label>Responsável *<Sel itens={cad.usuarios} value={form.responsavel_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, responsavel_id: v })} /></label>
          <label className="span4">Descrição *<textarea rows={3} value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label className="span2">Produto<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v, lote_id: '' })} /></label>
          <label>Lote<Sel itens={lotes.filter(l => !form.produto_id || l.produto_id === Number(form.produto_id))} value={form.lote_id} rotulo={l => l.numero} onChange={v => setForm({ ...form, lote_id: v })} /></label>
          <label>Quantidade<input type="number" step="any" value={form.quantidade} onChange={e => setForm({ ...form, quantidade: e.target.value })} /></label>
          <label className="span2">Serviço afetado<input value={form.servico_afetado} onChange={e => setForm({ ...form, servico_afetado: e.target.value })} /></label>
          <label className="check span2"><input type="checkbox" checked={form.bloqueio_estoque} onChange={e => setForm({ ...form, bloqueio_estoque: e.target.checked })} /> Bloquear estoque do lote (quarentena)</label>
          {['FORNECEDOR', 'RECEBIMENTO'].includes(form.origem) && <label className="span2">Fornecedor<Sel itens={cad.parceiros} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>}
          {form.origem === 'CLIENTE' && <label className="span2">Cliente<Sel itens={cad.parceiros} value={form.cliente_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, cliente_id: v })} /></label>}
          <label className="span3">Causa provável<input value={form.causa_provavel} onChange={e => setForm({ ...form, causa_provavel: e.target.value })} /></label>
          <label>Custo<input type="number" step="0.01" value={form.custo} onChange={e => setForm({ ...form, custo: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.evidencias} setLinhas={l => setForm({ ...form, evidencias: l })} nova={{ arquivo: '', tipo: 'FOTO', coletado_em: hoje(), descricao: '' }}
          colunas={[{ campo: 'arquivo', rotulo: 'Arquivo' }, { campo: 'tipo', rotulo: 'Tipo', opcoes: ['FOTO', 'LAUDO', 'DOCUMENTO', 'VIDEO', 'OUTRO'] }, { campo: 'coletado_em', rotulo: 'Coletado em', tipo: 'data' }, { campo: 'descricao', rotulo: 'Descrição' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0262 Quarentena e liberação ----------------------------------------------------------------------

export function Quarentenas() {
  const { pode } = useAuth()
  const cad = useCad()
  const lotes = useLotes()
  const [status, setStatus] = useState('RETIDA')
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/quarentenas${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [decisao, setDecisao] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/qualidade/quarentenas/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any, depois?: () => void) => tentar(() => api(`/qualidade/quarentenas/${sel.id}/${caminho}`, { body }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/quarentenas/${form.id}` : '/qualidade/quarentenas', { method: form.id ? 'PUT' : 'POST', body: {
    local_quarentena: form.local_quarentena, motivo: form.motivo, quantidade_bloqueada: n(form.quantidade_bloqueada), liberacao_permitida: form.liberacao_permitida || null, laudo: form.laudo || null,
    documento_qualidade: form.documento_qualidade, itens: form.itens.map((i: any) => ({ lote_id: n(i.lote_id), quantidade: Number(i.quantidade) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Quarentena e liberação</h1>{pode('QUA_QUARENTENA', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ local_quarentena: '', motivo: '', quantidade_bloqueada: '', liberacao_permitida: '', laudo: '', documento_qualidade: '', itens: [{ lote_id: '', quantidade: '' }] }) }}>Nova quarentena</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RETIDA', 'LIBERADA', 'LIBERADA_PARCIAL', 'REJEITADA', 'CANCELADA']} /></div>
      <p className="muted">Os lotes retidos ficam bloqueados no estoque. A decisão é por item (liberar, retrabalhar, devolver, sucatear), autorizada por usuário diferente de quem reteve; liberar exige laudo.</p>
      {erro && !form && !decisao && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Origem</th><th>Local quarentena</th><th>Motivo</th><th className="num">Qtd bloqueada</th><th>Documento</th><th>NC</th><th>Retido por</th><th>Decisão</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(q => <tr key={q.id} className={`clicavel${sel?.id === q.id ? ' selecionada' : ''}`} onClick={() => abrir(q.id)}><td>{q.numero}</td><td>{q.origem}</td><td>{q.local_quarentena}</td><td>{q.motivo}</td><td className="num">{num(q.quantidade_bloqueada, 2)}</td><td>{q.documento_qualidade}</td><td>{q.nc_numero ?? ''}</td><td>{q.retido_por_nome}</td><td>{dataBR(q.data_decisao)}</td><td><Situacao s={q.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma quarentena.</div>}</div>
      {sel && <>
        <h2>Quarentena {sel.numero}{sel.autorizado_por_nome && ` · autorizada por ${sel.autorizado_por_nome}`}{sel.laudo && ` · laudo ${sel.laudo}`}</h2>
        {sel.status === 'RETIDA' && <div className="botoes">
          {pode('QUA_QUARENTENA', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, quantidade_bloqueada: sel.quantidade_bloqueada ?? '', liberacao_permitida: sel.liberacao_permitida ?? '', laudo: sel.laudo ?? '', itens: sel.itens.map((i: any) => ({ lote_id: i.lote_id, quantidade: i.quantidade })) }) }}>Alterar</button>}
          {pode('QUA_QUARENTENA', 'decidir') && <button className="primario" onClick={() => setDecisao({ laudo: sel.laudo ?? '', observacao: '', itens: Object.fromEntries(sel.itens.map((i: any) => [i.id, 'LIBERAR'])) })}>Decidir</button>}
          {pode('QUA_QUARENTENA', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento (solta os lotes):'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>}
        {sel.liberacao_permitida && <p className="muted">Liberação permitida: {sel.liberacao_permitida}</p>}
        <div className="tabela"><table><thead><tr><th>Lote</th><th>Produto</th><th className="num">Quantidade</th><th>Situação do lote</th><th>Destino</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.lote}</td><td>{i.produto}</td><td className="num">{num(i.quantidade, 2)}</td><td><Situacao s={i.lote_status} /></td><td>{i.destino ?? ''}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {decisao && <Modal titulo={`Decisão da quarentena ${sel.numero}`} onFechar={() => setDecisao(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="tabela"><table><thead><tr><th>Lote</th><th className="num">Quantidade</th><th>Destino</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.lote}</td><td className="num">{num(i.quantidade, 2)}</td><td><Opcoes valor={decisao.itens[i.id]} onChange={v => setDecisao({ ...decisao, itens: { ...decisao.itens, [i.id]: v } })} opcoes={['LIBERAR', 'RETRABALHAR', 'DEVOLVER', 'SUCATEAR']} /></td></tr>)}</tbody></table></div>
        <div className="form"><label className="span4">Laudo<input value={decisao.laudo} onChange={e => setDecisao({ ...decisao, laudo: e.target.value })} /></label>
          <label className="span4">Observação<input value={decisao.observacao} onChange={e => setDecisao({ ...decisao, observacao: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setDecisao(null)}>Cancelar</button><button className="primario" onClick={() => acao('decidir', { laudo: decisao.laudo || null, observacao: decisao.observacao || null, itens: Object.entries(decisao.itens).map(([id, destino]) => ({ item_id: Number(id), destino })) }, () => setDecisao(null))}>Registrar decisão</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Quarentena ${form.numero}` : 'Nova quarentena'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['arq', 'Arquivos e evidências'], ['itens', 'Itens retidos']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">Local de quarentena *<input value={form.local_quarentena} onChange={e => setForm({ ...form, local_quarentena: e.target.value })} /></label>
          <label className="span2">Quantidade bloqueada<input type="number" step="any" placeholder="soma dos itens" value={form.quantidade_bloqueada} onChange={e => setForm({ ...form, quantidade_bloqueada: e.target.value })} /></label>
          <label className="span4">Motivo *<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
          <label className="span4">Liberação permitida (condição)<input value={form.liberacao_permitida} onChange={e => setForm({ ...form, liberacao_permitida: e.target.value })} /></label>
        </div>}
        {aba === 'arq' && <div className="form">
          <label className="span2">Documento da qualidade *<input value={form.documento_qualidade} onChange={e => setForm({ ...form, documento_qualidade: e.target.value })} /></label>
          <label className="span2">Laudo<input value={form.laudo} onChange={e => setForm({ ...form, laudo: e.target.value })} /></label>
        </div>}
        {aba === 'itens' && <Grade cad={cad} lotes={lotes} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ lote_id: '', quantidade: '' }}
          colunas={[{ campo: 'lote_id', rotulo: 'Lote', tipo: 'lote' }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0263 CAPA -------------------------------------------------------------------------------------------

export function Capas() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ status: 'ABERTA,EM_EXECUCAO,EM_VERIFICACAO', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/capas?${qs(filtro)}`)
  const [ncs, setNcs] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [verificar, setVerificar] = useState<any>(null)
  const [novaAcao, setNovaAcao] = useState<any>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { api('/qualidade/nao-conformidades?status=EM_ANALISE,EM_TRATAMENTO').then(setNcs).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/qualidade/capas/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any, depois?: () => void) => tentar(() => api(`/qualidade/capas/${sel.id}/${caminho}`, { body }), setErro, r => { depois?.(); setSel(r); carregar() })
  const acaoIn = (a: any) => ({ descricao: a.descricao, responsavel_id: n(a.responsavel_id), prazo: a.prazo, evidencia: a.evidencia || null })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/capas/${form.id}` : '/qualidade/capas', { method: form.id ? 'PUT' : 'POST', body: {
    tipo: form.tipo, nao_conformidade_id: n(form.nao_conformidade_id), titulo: form.titulo, causa_raiz: form.causa_raiz, metodo_analise: form.metodo_analise, acao_imediata: form.acao_imediata,
    acao_corretiva: form.acao_corretiva, dono_id: n(form.dono_id), data_limite: form.data_limite, criterio_eficacia: form.criterio_eficacia, acoes: form.acoes.map(acaoIn) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Ação corretiva e preventiva (CAPA)</h1>{pode('QUA_CAPA', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ tipo: 'CORRETIVA', nao_conformidade_id: '', titulo: '', causa_raiz: '', metodo_analise: 'CINCO_PORQUES', acao_imediata: '', acao_corretiva: '', dono_id: '', data_limite: hoje(30), criterio_eficacia: '', acoes: [{ descricao: '', responsavel_id: '', prazo: hoje(15) }] }) }}>Nova CAPA</button>}</div>
      <div className="filtros"><label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="ABERTA,EM_EXECUCAO,EM_VERIFICACAO">Em andamento</option><option value="">Todas</option>{['ENCERRADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label>
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['CORRETIVA', 'PREVENTIVA']} vazio="Todos" /></div>
      <p className="muted">A CAPA corretiva parte de NC já analisada. Concluídas todas as ações (com evidência), a eficácia é verificada por quem não é o dono; ineficaz, volta à execução com nova ação.</p>
      {erro && !form && !verificar && !novaAcao && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>NC</th><th>Título</th><th>Método</th><th>Dono</th><th>Data limite</th><th className="num">Ações</th><th>Eficaz</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}${c.vencida ? ' alerta' : ''}`} onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.tipo}</td><td>{c.nc_numero ?? ''}</td><td>{c.titulo}</td><td>{c.metodo_analise.replace(/_/g, ' ')}</td><td>{c.dono}</td><td>{dataBR(c.data_limite)}{c.vencida && ' (vencida)'}</td><td className="num">{c.acoes.filter((a: any) => a.status === 'CONCLUIDA').length}/{c.acoes.length}</td><td>{c.eficaz === null ? '' : c.eficaz ? 'sim' : 'não'}</td><td><Situacao s={c.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma CAPA.</div>}</div>
      {sel && <>
        <h2>CAPA {sel.numero} · {sel.titulo}{sel.verificado_por_nome && ` · verificada por ${sel.verificado_por_nome}`}</h2>
        <div className="botoes">
          {sel.status === 'ABERTA' && pode('QUA_CAPA', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, nao_conformidade_id: sel.nao_conformidade_id ?? '', acoes: sel.acoes.map((a: any) => ({ descricao: a.descricao, responsavel_id: a.responsavel_id, prazo: a.prazo, evidencia: a.evidencia ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'ABERTA' && pode('QUA_CAPA', 'executar') && <button className="primario" onClick={() => acao('executar', {})}>Iniciar execução</button>}
          {['ABERTA', 'EM_EXECUCAO'].includes(sel.status) && pode('QUA_CAPA', 'alterar') && <button onClick={() => setNovaAcao({ descricao: '', responsavel_id: '', prazo: sel.data_limite })}>Incluir ação</button>}
          {sel.status === 'EM_VERIFICACAO' && pode('QUA_CAPA', 'verificar') && <button className="primario" onClick={() => setVerificar({ eficaz: true, verificacao: '', nova: { descricao: '', responsavel_id: '', prazo: hoje(15) } })}>Verificar eficácia</button>}
          {['ABERTA', 'EM_EXECUCAO', 'EM_VERIFICACAO'].includes(sel.status) && pode('QUA_CAPA', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <div className="form"><p className="span2"><b>Causa raiz:</b> {sel.causa_raiz}</p><p className="span2"><b>Ação imediata:</b> {sel.acao_imediata}</p>
          <p className="span2"><b>Ação corretiva:</b> {sel.acao_corretiva}</p><p className="span2"><b>Critério de eficácia:</b> {sel.criterio_eficacia}</p>
          {sel.verificacao && <p className="span4"><b>Verificação:</b> {sel.verificacao}</p>}</div>
        <div className="tabela"><table><thead><tr><th>Ação</th><th>Responsável</th><th>Prazo</th><th>Evidência</th><th>Situação</th><th /></tr></thead>
          <tbody>{sel.acoes.map((a: any) => <tr key={a.id} className={a.atrasada ? 'alerta' : ''}><td>{a.descricao}</td><td>{a.responsavel}</td><td>{dataBR(a.prazo)}{a.atrasada && ' (atrasada)'}</td><td>{a.evidencia}</td><td><Situacao s={a.status} /></td>
            <td>{a.status === 'PENDENTE' && sel.status === 'EM_EXECUCAO' && pode('QUA_CAPA', 'executar') && <button className="pequeno" onClick={async () => { const ev = await pedirTexto('Evidência da conclusão:'); if (ev && ev.trim()) acao(`acoes/${a.id}/concluir`, { evidencia: ev.trim() }) }}>Concluir</button>}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {novaAcao && <Modal estreito titulo="Incluir ação" onFechar={() => setNovaAcao(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Descrição<input value={novaAcao.descricao} onChange={e => setNovaAcao({ ...novaAcao, descricao: e.target.value })} /></label>
          <label className="span2">Responsável<Sel itens={cad.usuarios} value={novaAcao.responsavel_id} rotulo={u => u.nome} onChange={v => setNovaAcao({ ...novaAcao, responsavel_id: v })} /></label>
          <label className="span2">Prazo<input type="date" value={novaAcao.prazo} onChange={e => setNovaAcao({ ...novaAcao, prazo: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setNovaAcao(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/qualidade/capas/${sel.id}/acoes`, { body: acaoIn(novaAcao) }), setErro, r => { setNovaAcao(null); setSel(r); carregar() })}>Incluir</button></div>
      </Modal>}
      {verificar && <Modal estreito titulo={`Eficácia da CAPA ${sel.numero}`} onFechar={() => setVerificar(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="check span4"><input type="checkbox" checked={verificar.eficaz} onChange={e => setVerificar({ ...verificar, eficaz: e.target.checked })} /> Ação eficaz (critério: {sel.criterio_eficacia})</label>
          <label className="span4">Verificação *<textarea rows={3} value={verificar.verificacao} onChange={e => setVerificar({ ...verificar, verificacao: e.target.value })} /></label>
          {!verificar.eficaz && <><label className="span4">Nova ação *<input value={verificar.nova.descricao} onChange={e => setVerificar({ ...verificar, nova: { ...verificar.nova, descricao: e.target.value } })} /></label>
            <label className="span2">Responsável<Sel itens={cad.usuarios} value={verificar.nova.responsavel_id} rotulo={u => u.nome} onChange={v => setVerificar({ ...verificar, nova: { ...verificar.nova, responsavel_id: v } })} /></label>
            <label className="span2">Prazo<input type="date" value={verificar.nova.prazo} onChange={e => setVerificar({ ...verificar, nova: { ...verificar.nova, prazo: e.target.value } })} /></label></>}</div>
        <div className="botoes"><button onClick={() => setVerificar(null)}>Cancelar</button><button className="primario" onClick={() => acao('verificar', { eficaz: verificar.eficaz, verificacao: verificar.verificacao, nova_acao: verificar.eficaz ? null : acaoIn(verificar.nova) }, () => setVerificar(null))}>Registrar</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `CAPA ${form.numero}` : 'Nova CAPA'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['acoes', 'Ações']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['CORRETIVA', 'PREVENTIVA']} /></label>
          <label className="span3">Não conformidade<Sel itens={ncs} value={form.nao_conformidade_id} rotulo={x => `NC ${x.numero} - ${x.descricao.slice(0, 60)}`} vazio={form.tipo === 'PREVENTIVA' ? '(preventiva)' : ''} onChange={v => setForm({ ...form, nao_conformidade_id: v })} /></label>
          <label className="span4">Título *<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
          <label className="span3">Causa raiz *<textarea rows={2} value={form.causa_raiz} onChange={e => setForm({ ...form, causa_raiz: e.target.value })} /></label>
          <label>Método de análise<Opcoes valor={form.metodo_analise} onChange={v => setForm({ ...form, metodo_analise: v })} opcoes={['CINCO_PORQUES', 'ISHIKAWA', 'PDCA', 'A3', 'OITO_D', 'FMEA']} /></label>
          <label className="span2">Ação imediata *<input value={form.acao_imediata} onChange={e => setForm({ ...form, acao_imediata: e.target.value })} /></label>
          <label className="span2">Ação corretiva *<input value={form.acao_corretiva} onChange={e => setForm({ ...form, acao_corretiva: e.target.value })} /></label>
          <label className="span2">Dono da ação *<Sel itens={cad.usuarios} value={form.dono_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, dono_id: v })} /></label>
          <label>Data limite<input type="date" value={form.data_limite} onChange={e => setForm({ ...form, data_limite: e.target.value })} /></label>
          <label className="span4">Critério de eficácia *<input value={form.criterio_eficacia} onChange={e => setForm({ ...form, criterio_eficacia: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.acoes} setLinhas={l => setForm({ ...form, acoes: l })} nova={{ descricao: '', responsavel_id: '', prazo: form.data_limite }}
          colunas={[{ campo: 'descricao', rotulo: 'Descrição' }, { campo: 'responsavel_id', rotulo: 'Responsável', tipo: 'usuario' }, { campo: 'prazo', rotulo: 'Prazo', tipo: 'data' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0264 Auditorias internas -------------------------------------------------------------------------------

export function AuditoriasInternas() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/auditorias${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [concluir, setConcluir] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/qualidade/auditorias/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any, depois?: () => void) => tentar(() => api(`/qualidade/auditorias/${sel.id}/${caminho}`, { body }), setErro, r => { depois?.(); setSel(r); carregar() })
  const campos = ['programa_auditoria', 'norma_criterio', 'processo', 'auditor', 'auditado', 'data_prevista', 'escopo']
  const salvar = () => tentar(() => api(form.id ? `/qualidade/auditorias/${form.id}` : '/qualidade/auditorias', { method: form.id ? 'PUT' : 'POST', body: {
    ...Object.fromEntries(campos.map(c => [c, form[c]])), achados: form.achados.map((a: any) => ({ requisito: a.requisito, descricao: a.descricao, evidencia: a.evidencia, gravidade: a.gravidade })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Auditorias internas</h1>{pode('QUA_AUDITORIAS', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ programa_auditoria: '', norma_criterio: 'ISO 9001:2015', processo: '', auditor: '', auditado: '', data_prevista: hoje(7), escopo: '', achados: [] }) }}>Nova auditoria</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['PLANEJADA', 'EM_EXECUCAO', 'CONCLUIDA', 'ENCERRADA', 'CANCELADA']} /></div>
      <p className="muted">Achados são registrados durante a execução. Na conclusão, achado de não conformidade (menor ou maior) abre NC com origem auditoria; a auditoria só se encerra com as NC dos achados encerradas.</p>
      {erro && !form && !concluir && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Programa</th><th>Norma</th><th>Processo</th><th>Auditor</th><th>Auditado</th><th>Prevista</th><th>Realizada</th><th className="num">Achados</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => abrir(a.id)}><td>{a.numero}</td><td>{a.programa_auditoria}</td><td>{a.norma_criterio}</td><td>{a.processo}</td><td>{a.auditor}</td><td>{a.auditado}</td><td>{dataBR(a.data_prevista)}</td><td>{dataBR(a.data_realizada)}</td><td className="num">{a.achados.length}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma auditoria.</div>}</div>
      {sel && <>
        <h2>Auditoria {sel.numero} · {sel.processo}</h2>
        <div className="botoes">
          {['PLANEJADA', 'EM_EXECUCAO'].includes(sel.status) && pode('QUA_AUDITORIAS', 'alterar') && <button onClick={() => { setAba(sel.status === 'EM_EXECUCAO' ? 'achados' : 'id'); setForm({ ...sel, achados: sel.achados.map((a: any) => ({ requisito: a.requisito, descricao: a.descricao, evidencia: a.evidencia, gravidade: a.gravidade })) }) }}>{sel.status === 'EM_EXECUCAO' ? 'Registrar achados' : 'Alterar'}</button>}
          {sel.status === 'PLANEJADA' && pode('QUA_AUDITORIAS', 'executar') && <button className="primario" onClick={() => acao('iniciar', {})}>Iniciar execução</button>}
          {sel.status === 'EM_EXECUCAO' && pode('QUA_AUDITORIAS', 'concluir') && <button className="primario" onClick={() => setConcluir({ achados_resumo: '', plano_tratamento: '' })}>Concluir</button>}
          {sel.status === 'CONCLUIDA' && pode('QUA_AUDITORIAS', 'encerrar') && <button className="primario" onClick={async () => (await confirmar('Encerrar a auditoria?')) && acao('encerrar', {})}>Encerrar</button>}
          {['PLANEJADA', 'EM_EXECUCAO'].includes(sel.status) && pode('QUA_AUDITORIAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">Escopo: {sel.escopo}{sel.achados_resumo && ` · Resumo: ${sel.achados_resumo}`}{sel.plano_tratamento && ` · Plano: ${sel.plano_tratamento}`}</p>
        <div className="tabela"><table><thead><tr><th>Requisito</th><th>Descrição</th><th>Evidência</th><th>Gravidade</th><th>NC</th></tr></thead>
          <tbody>{sel.achados.map((a: any) => <tr key={a.id}><td>{a.requisito}</td><td>{a.descricao}</td><td>{a.evidencia}</td><td>{a.gravidade.replace(/_/g, ' ')}</td><td>{a.nc_numero ? <>{a.nc_numero} <Situacao s={a.nc_status} /></> : ''}</td></tr>)}</tbody></table>
          {sel.achados.length === 0 && <div className="vazio">Sem achados.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {concluir && <Modal estreito titulo={`Concluir auditoria ${sel.numero}`} onFechar={() => setConcluir(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Resumo dos achados *<textarea rows={3} value={concluir.achados_resumo} onChange={e => setConcluir({ ...concluir, achados_resumo: e.target.value })} /></label>
          <label className="span4">Plano de tratamento<textarea rows={3} value={concluir.plano_tratamento} onChange={e => setConcluir({ ...concluir, plano_tratamento: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setConcluir(null)}>Cancelar</button><button className="primario" onClick={() => acao('concluir', { achados_resumo: concluir.achados_resumo, plano_tratamento: concluir.plano_tratamento || null }, () => setConcluir(null))}>Concluir</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Auditoria ${form.numero}` : 'Nova auditoria'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['achados', 'Achados']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Programa de auditoria *<input value={form.programa_auditoria} onChange={e => setForm({ ...form, programa_auditoria: e.target.value })} /></label>
          <label className="span2">Norma / critério *<input value={form.norma_criterio} onChange={e => setForm({ ...form, norma_criterio: e.target.value })} /></label>
          <label className="span2">Processo *<input value={form.processo} onChange={e => setForm({ ...form, processo: e.target.value })} /></label>
          <label>Data prevista<input type="date" value={form.data_prevista} onChange={e => setForm({ ...form, data_prevista: e.target.value })} /></label>
          <label className="span2">Auditor *<input list="qua-usuarios" value={form.auditor} onChange={e => setForm({ ...form, auditor: e.target.value })} /></label>
          <label className="span2">Auditado *<input list="qua-usuarios" value={form.auditado} onChange={e => setForm({ ...form, auditado: e.target.value })} /></label>
          <datalist id="qua-usuarios">{cad.usuarios.map(u => <option key={u.id} value={u.nome} />)}</datalist>
          <label className="span4">Escopo *<textarea rows={3} value={form.escopo} onChange={e => setForm({ ...form, escopo: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.achados} setLinhas={l => setForm({ ...form, achados: l })} nova={{ requisito: '', descricao: '', evidencia: '', gravidade: 'OBSERVACAO' }}
          colunas={[{ campo: 'requisito', rotulo: 'Requisito' }, { campo: 'descricao', rotulo: 'Descrição' }, { campo: 'evidencia', rotulo: 'Evidência' }, { campo: 'gravidade', rotulo: 'Gravidade', opcoes: ['OBSERVACAO', 'MELHORIA', 'NC_MENOR', 'NC_MAIOR'] }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0265 Homologação de fornecedores --------------------------------------------------------------------------

export function HomologacaoQualidade() {
  const { pode } = useAuth()
  const cad = useCad()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/homologacoes${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/qualidade/homologacoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any) => tentar(() => api(`/qualidade/homologacoes/${sel.id}/${caminho}`, { body }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/homologacoes/${form.id}` : '/qualidade/homologacoes', { method: form.id ? 'PUT' : 'POST', body: {
    fornecedor_id: n(form.fornecedor_id), categoria: form.categoria, avaliacao_capacidade: form.avaliacao_capacidade || null, questionario: form.questionario || null, certificacao: form.certificacao || null,
    certificacao_validade: form.certificacao_validade || null, criticidade: form.criticidade, documentos_legais: form.documentos_legais || null,
    criterios: form.criterios.map((c: any) => ({ criterio: c.criterio, peso: Number(c.peso), nota: Number(c.nota), evidencia: c.evidencia || null })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const pontuacao = (cs: any[]) => { const p = cs.reduce((s, c) => s + Number(c.peso || 0), 0); return p ? cs.reduce((s, c) => s + Number(c.peso || 0) * Number(c.nota || 0), 0) / p * 10 : 0 }
  return (
    <>
      <div className="topo"><h1>Homologação de fornecedores (qualidade)</h1>{pode('QUA_HOMOLOGACAO', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ fornecedor_id: '', categoria: 'MATERIA_PRIMA', avaliacao_capacidade: '', questionario: '', certificacao: '', certificacao_validade: '', criticidade: 'MEDIA', documentos_legais: '', criterios: [{ criterio: 'Qualidade', peso: 40, nota: '', evidencia: '' }, { criterio: 'Prazo', peso: 30, nota: '', evidencia: '' }, { criterio: 'Capacidade', peso: 30, nota: '', evidencia: '' }] }) }}>Nova homologação</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['EM_AVALIACAO', 'HOMOLOGADO', 'HOMOLOGADO_CONDICIONAL', 'REPROVADO', 'SUSPENSO']} /></div>
      <p className="muted">Pontuação ponderada (0 a 100): 70 ou mais homologa; 50 a 69 homologa com condição; abaixo de 50 reprova (com justificativa). A decisão atualiza a situação do fornecedor em Compras e vale 12 meses (criticidade alta) ou 24 meses.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Fornecedor</th><th>Categoria</th><th>Criticidade</th><th>Certificação</th><th className="num">Pontuação</th><th>Validade</th><th>Vigente</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(h => <tr key={h.id} className={`clicavel${sel?.id === h.id ? ' selecionada' : ''}`} onClick={() => abrir(h.id)}><td>{h.numero}</td><td>{h.fornecedor}</td><td>{h.categoria.replace(/_/g, ' ')}</td><td>{h.criticidade}</td><td>{h.certificacao}{h.certificacao_validade && ` até ${dataBR(h.certificacao_validade)}`}</td><td className="num">{num(h.pontuacao, 1)}</td><td>{dataBR(h.validade)}</td><td>{h.vigente ? 'sim' : ''}</td><td><Situacao s={h.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma homologação.</div>}</div>
      {sel && <>
        <h2>Homologação {sel.numero} · {sel.fornecedor}{sel.avaliado_por_nome && ` · avaliada por ${sel.avaliado_por_nome} em ${dataBR(sel.avaliado_em)}`}</h2>
        <div className="botoes">
          {sel.status === 'EM_AVALIACAO' && pode('QUA_HOMOLOGACAO', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, avaliacao_capacidade: sel.avaliacao_capacidade ?? '', questionario: sel.questionario ?? '', certificacao: sel.certificacao ?? '', certificacao_validade: sel.certificacao_validade ?? '', documentos_legais: sel.documentos_legais ?? '', criterios: sel.criterios.map((c: any) => ({ criterio: c.criterio, peso: c.peso, nota: c.nota, evidencia: c.evidencia ?? '' })) }) }}>Alterar</button>}
          {sel.status === 'EM_AVALIACAO' && pode('QUA_HOMOLOGACAO', 'avaliar') && <button className="primario" onClick={async () => { const j = sel.pontuacao >= 70 ? '' : await pedirTexto(`Pontuação ${num(sel.pontuacao, 1)}: justificativa (mín. 10 caracteres):`); if (j !== null) acao('avaliar', { justificativa: j || null }) }}>Avaliar</button>}
          {['HOMOLOGADO', 'HOMOLOGADO_CONDICIONAL'].includes(sel.status) && pode('QUA_HOMOLOGACAO', 'suspender') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da suspensão:'); if (m) acao('suspender', { motivo: m }) }}>Suspender</button>}
        </div>
        {sel.justificativa && <p className="muted">Justificativa: {sel.justificativa}</p>}
        <div className="tabela"><table><thead><tr><th>Critério</th><th className="num">Peso</th><th className="num">Nota (0-10)</th><th>Evidência</th></tr></thead>
          <tbody>{sel.criterios.map((c: any) => <tr key={c.id}><td>{c.criterio}</td><td className="num">{num(c.peso, 0)}</td><td className="num">{num(c.nota, 1)}</td><td>{c.evidencia}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Homologação ${form.numero}` : 'Nova homologação'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['arq', 'Arquivos e evidências'], ['crit', 'Critérios']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">Fornecedor *<Sel itens={cad.parceiros} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label>Categoria<Opcoes valor={form.categoria} onChange={v => setForm({ ...form, categoria: v })} opcoes={['MATERIA_PRIMA', 'MATERIAL', 'SERVICO', 'EMBALAGEM', 'LOGISTICA', 'EQUIPAMENTO']} /></label>
          <label>Criticidade<Opcoes valor={form.criticidade} onChange={v => setForm({ ...form, criticidade: v })} opcoes={['BAIXA', 'MEDIA', 'ALTA']} /></label>
          <label className="span4">Avaliação de capacidade<textarea rows={2} value={form.avaliacao_capacidade} onChange={e => setForm({ ...form, avaliacao_capacidade: e.target.value })} /></label>
          <label className="span4">Questionário<textarea rows={2} value={form.questionario} onChange={e => setForm({ ...form, questionario: e.target.value })} /></label>
          <label className="span2">Certificação<input value={form.certificacao} onChange={e => setForm({ ...form, certificacao: e.target.value })} /></label>
          <label>Validade da certificação<input type="date" value={form.certificacao_validade} onChange={e => setForm({ ...form, certificacao_validade: e.target.value })} /></label>
        </div>}
        {aba === 'arq' && <div className="form"><label className="span4">Documentos legais<textarea rows={3} value={form.documentos_legais} onChange={e => setForm({ ...form, documentos_legais: e.target.value })} /></label>
          <p className="span4 muted">Criticidade alta exige certificação válida e documentos legais; matéria-prima ou criticidade alta exige a avaliação de capacidade.</p></div>}
        {aba === 'crit' && <><Grade cad={cad} linhas={form.criterios} setLinhas={l => setForm({ ...form, criterios: l })} nova={{ criterio: '', peso: '', nota: '', evidencia: '' }}
          colunas={[{ campo: 'criterio', rotulo: 'Critério' }, { campo: 'peso', rotulo: 'Peso', tipo: 'numero' }, { campo: 'nota', rotulo: 'Nota (0-10)', tipo: 'numero' }, { campo: 'evidencia', rotulo: 'Evidência' }]} />
          <p className="muted">Pesos somam 100; nota abaixo de 5 exige evidência. Pontuação prevista: {num(pontuacao(form.criterios), 1)}</p></>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0266 Certificações e calibrações ---------------------------------------------------------------------------

export function Calibracoes() {
  const { pode } = useAuth()
  const cad = useCad()
  const [situacao, setSituacao] = useState('')
  const instrumentos = useLista(`/qualidade/instrumentos${situacao ? `?situacao=${situacao}` : ''}`)
  const [status, setStatus] = useState('')
  const calibracoes = useLista(`/qualidade/calibracoes${status ? `?status=${status}` : ''}`)
  const [inst, setInst] = useState<any>(null)
  const [sel, setSel] = useState<any>(null)
  const [formInst, setFormInst] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const erro = instrumentos.erro || calibracoes.erro
  const setErro = (m: string) => { instrumentos.setErro(m); calibracoes.setErro('') }
  const recarregar = () => { instrumentos.carregar(); calibracoes.carregar() }
  const abrirInst = (id: number) => api(`/qualidade/instrumentos/${id}`).then(setInst).catch(e => setErro(e.message))
  const abrir = (id: number) => api(`/qualidade/calibracoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any) => tentar(() => api(`/qualidade/calibracoes/${sel.id}/${caminho}`, { body }), setErro, r => { setSel(r); recarregar(); if (inst?.id === r.instrumento_id) abrirInst(inst.id) })
  const salvarInst = () => tentar(() => api(formInst.id ? `/qualidade/instrumentos/${formInst.id}` : '/qualidade/instrumentos', { method: formInst.id ? 'PUT' : 'POST', body: {
    codigo: formInst.codigo, descricao: formInst.descricao, tipo: formInst.tipo || null, fabricante: formInst.fabricante || null, numero_serie: formInst.numero_serie || null, faixa: formInst.faixa || null,
    tolerancia: Number(formInst.tolerancia), periodicidade_meses: Number(formInst.periodicidade_meses), localizacao: formInst.localizacao || null, ativo: formInst.ativo } }), setErro, r => { setFormInst(null); setInst(r); recarregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/calibracoes/${form.id}` : '/qualidade/calibracoes', { method: form.id ? 'PUT' : 'POST', body: {
    instrumento_id: n(form.instrumento_id), tipo_calibracao: form.tipo_calibracao, laboratorio: form.laboratorio, acreditacao: form.acreditacao || null, data_execucao: form.data_execucao,
    proxima_validade: form.proxima_validade || null, incerteza: n(form.incerteza), certificado: form.certificado || null,
    pontos: form.pontos.map((p: any) => ({ grandeza: p.grandeza, valor_padrao: Number(p.valor_padrao), valor_medido: Number(p.valor_medido) })) } }), setErro, r => { setForm(null); setSel(r); recarregar() })
  const novaCalibracao = (instrumento_id: any) => { setAba('id'); setForm({ instrumento_id, tipo_calibracao: 'EXTERNA', laboratorio: '', acreditacao: '', data_execucao: hoje(), proxima_validade: '', incerteza: '', certificado: '', pontos: [{ grandeza: '', valor_padrao: '', valor_medido: '' }] }) }
  return (
    <>
      <div className="topo"><h1>Certificações e calibrações</h1>
        {pode('QUA_CALIBRACAO', 'incluir') && <><button onClick={() => setFormInst({ codigo: '', descricao: '', tipo: '', fabricante: '', numero_serie: '', faixa: '', tolerancia: '', periodicidade_meses: 12, localizacao: '', ativo: true })}>Novo instrumento</button>
          <button className="primario" onClick={() => novaCalibracao(inst?.id ?? '')}>Nova calibração</button></>}</div>
      <p className="muted">Efetivada a calibração, desvio dentro da tolerância do instrumento aprova e renova a validade; fora dela reprova e bloqueia o instrumento. Instrumento vencido ou bloqueado não é aceito na inspeção.</p>
      {erro && !form && !formInst && <div className="erro">{erro}</div>}
      <h2>Instrumentos</h2>
      <div className="filtros"><Lista rotulo="Situação" valor={situacao} onChange={setSituacao} opcoes={['ATIVO', 'VENCIDO', 'BLOQUEADO', 'INATIVO']} /></div>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th>Tipo</th><th>Faixa</th><th className="num">Tolerância</th><th className="num">Periodicidade</th><th>Localização</th><th>Próxima validade</th><th>Situação</th></tr></thead>
        <tbody>{instrumentos.lista.map(i => <tr key={i.id} className={`clicavel${inst?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrirInst(i.id)}><td>{i.codigo}</td><td>{i.descricao}</td><td>{i.tipo}</td><td>{i.faixa}</td><td className="num">{i.tolerancia}</td><td className="num">{i.periodicidade_meses} meses</td><td>{i.localizacao}</td><td>{dataBR(i.proxima_validade)}</td><td><Situacao s={i.situacao} /></td></tr>)}</tbody></table>
        {instrumentos.lista.length === 0 && <div className="vazio">Nenhum instrumento.</div>}</div>
      {inst && <>
        <h2>Instrumento {inst.codigo} · {inst.descricao}{inst.motivo_bloqueio && ` · ${inst.motivo_bloqueio}`}</h2>
        <div className="botoes">
          {pode('QUA_CALIBRACAO', 'alterar') && <button onClick={() => setFormInst({ ...inst, tipo: inst.tipo ?? '', fabricante: inst.fabricante ?? '', numero_serie: inst.numero_serie ?? '', faixa: inst.faixa ?? '', localizacao: inst.localizacao ?? '', ativo: inst.status !== 'INATIVO' })}>Alterar</button>}
          {pode('QUA_CALIBRACAO', 'bloquear') && inst.status !== 'INATIVO' && <button className={inst.status === 'BLOQUEADO' ? '' : 'perigo'} onClick={async () => { const bloquear = inst.status !== 'BLOQUEADO'; const m = bloquear ? await pedirMotivo('Motivo do bloqueio:') : 'Desbloqueio'; if (m) tentar(() => api(`/qualidade/instrumentos/${inst.id}/bloqueio`, { body: { bloquear, motivo: bloquear ? m : null } }), setErro, r => { setInst(r); recarregar() }) }}>{inst.status === 'BLOQUEADO' ? 'Desbloquear' : 'Bloquear'}</button>}
          {pode('QUA_CALIBRACAO', 'incluir') && <button onClick={() => novaCalibracao(inst.id)}>Calibrar</button>}
        </div>
        <Eventos eventos={inst.eventos} />
      </>}
      <h2>Calibrações</h2>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RASCUNHO', 'APROVADA', 'REPROVADA', 'CANCELADA']} /></div>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Instrumento</th><th>Tipo</th><th>Laboratório</th><th>Execução</th><th>Próxima validade</th><th className="num">Incerteza</th><th>Certificado</th><th>Resultado</th><th>Situação</th></tr></thead>
        <tbody>{calibracoes.lista.map(c => <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.instrumento}</td><td>{c.tipo_calibracao}</td><td>{c.laboratorio}{c.acreditacao && ` (${c.acreditacao})`}</td><td>{dataBR(c.data_execucao)}</td><td>{dataBR(c.proxima_validade)}</td><td className="num">{c.incerteza ?? ''}</td><td>{c.certificado}</td><td><Situacao s={c.resultado} /></td><td><Situacao s={c.status} /></td></tr>)}</tbody></table>
        {calibracoes.lista.length === 0 && <div className="vazio">Nenhuma calibração.</div>}</div>
      {sel && <>
        <h2>Calibração {sel.numero} · {sel.instrumento} · tolerância {sel.tolerancia}</h2>
        {sel.status === 'RASCUNHO' && <div className="botoes">
          {pode('QUA_CALIBRACAO', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, acreditacao: sel.acreditacao ?? '', incerteza: sel.incerteza ?? '', certificado: sel.certificado ?? '', pontos: sel.pontos.map((p: any) => ({ grandeza: p.grandeza, valor_padrao: p.valor_padrao, valor_medido: p.valor_medido })) }) }}>Alterar</button>}
          {pode('QUA_CALIBRACAO', 'efetivar') && <button className="primario" onClick={async () => (await confirmar(`Efetivar a calibração (${sel.resultado ?? 'resultado pelos pontos'})?`)) && acao('efetivar', {})}>Efetivar</button>}
          {pode('QUA_CALIBRACAO', 'alterar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>}
        <div className="tabela"><table><thead><tr><th>Grandeza</th><th className="num">Valor padrão</th><th className="num">Valor medido</th><th className="num">Desvio</th></tr></thead>
          <tbody>{sel.pontos.map((p: any) => <tr key={p.id} className={Math.abs(Number(p.desvio)) > Number(sel.tolerancia) ? 'alerta' : ''}><td>{p.grandeza}</td><td className="num">{p.valor_padrao}</td><td className="num">{p.valor_medido}</td><td className="num">{p.desvio}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {formInst && <Modal titulo={formInst.id ? `Instrumento ${formInst.codigo}` : 'Novo instrumento'} onFechar={() => setFormInst(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label>Código *<input value={formInst.codigo} onChange={e => setFormInst({ ...formInst, codigo: e.target.value })} /></label>
          <label className="span3">Descrição *<input value={formInst.descricao} onChange={e => setFormInst({ ...formInst, descricao: e.target.value })} /></label>
          {[['tipo', 'Tipo'], ['fabricante', 'Fabricante'], ['numero_serie', 'Número de série'], ['faixa', 'Faixa'], ['localizacao', 'Localização']].map(([c, r]) => <label key={c} className="span2">{r}<input value={formInst[c]} onChange={e => setFormInst({ ...formInst, [c]: e.target.value })} /></label>)}
          <label>Tolerância *<input type="number" step="any" value={formInst.tolerancia} onChange={e => setFormInst({ ...formInst, tolerancia: e.target.value })} /></label>
          <label>Periodicidade (meses)<input type="number" min={1} value={formInst.periodicidade_meses} onChange={e => setFormInst({ ...formInst, periodicidade_meses: e.target.value })} /></label>
          <label className="check span2"><input type="checkbox" checked={formInst.ativo} onChange={e => setFormInst({ ...formInst, ativo: e.target.checked })} /> Ativo</label>
        </div>
        <div className="botoes"><button onClick={() => setFormInst(null)}>Cancelar</button><button className="primario" onClick={salvarInst}>Salvar</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Calibração ${form.numero}` : 'Nova calibração'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['arq', 'Arquivos e evidências'], ['pontos', 'Pontos']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          <label className="span2">Instrumento *<Sel itens={instrumentos.lista} value={form.instrumento_id} rotulo={i => `${i.codigo} - ${i.descricao}`} onChange={v => setForm({ ...form, instrumento_id: v })} /></label>
          <label>Tipo de calibração<Opcoes valor={form.tipo_calibracao} onChange={v => setForm({ ...form, tipo_calibracao: v })} opcoes={['INTERNA', 'EXTERNA', 'VERIFICACAO']} /></label>
          <label>Data de execução<input type="date" value={form.data_execucao} onChange={e => setForm({ ...form, data_execucao: e.target.value })} /></label>
          <label className="span2">Laboratório *<input value={form.laboratorio} onChange={e => setForm({ ...form, laboratorio: e.target.value })} /></label>
          <label>Acreditação<input value={form.acreditacao} onChange={e => setForm({ ...form, acreditacao: e.target.value })} /></label>
          <label>Próxima validade<input type="date" value={form.proxima_validade ?? ''} onChange={e => setForm({ ...form, proxima_validade: e.target.value })} /></label>
          <label>Incerteza<input type="number" step="any" value={form.incerteza} onChange={e => setForm({ ...form, incerteza: e.target.value })} /></label>
        </div>}
        {aba === 'arq' && <div className="form"><label className="span4">Certificado (exigido para efetivar)<input value={form.certificado} onChange={e => setForm({ ...form, certificado: e.target.value })} /></label></div>}
        {aba === 'pontos' && <Grade cad={cad} linhas={form.pontos} setLinhas={l => setForm({ ...form, pontos: l })} nova={{ grandeza: '', valor_padrao: '', valor_medido: '' }}
          colunas={[{ campo: 'grandeza', rotulo: 'Grandeza' }, { campo: 'valor_padrao', rotulo: 'Valor padrão', tipo: 'numero' }, { campo: 'valor_medido', rotulo: 'Valor medido', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0267 Reclamações e garantia ---------------------------------------------------------------------------------

export function Reclamacoes() {
  const { pode } = useAuth()
  const cad = useCad()
  const lotes = useLotes()
  const [status, setStatus] = useState('ABERTA,EM_ANALISE,RESPONDIDA')
  const { lista, carregar, erro, setErro } = useLista(`/qualidade/reclamacoes${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [passo, setPasso] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/qualidade/reclamacoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any, depois?: () => void) => tentar(() => api(`/qualidade/reclamacoes/${sel.id}/${caminho}`, { body }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/reclamacoes/${form.id}` : '/qualidade/reclamacoes', { method: form.id ? 'PUT' : 'POST', body: {
    cliente_id: n(form.cliente_id), produto_id: n(form.produto_id), nota_venda: form.nota_venda, lote_id: n(form.lote_id), serie: form.serie || null, data_abertura: form.data_abertura || null,
    descricao_falha: form.descricao_falha, severidade: form.severidade, evidencias: form.evidencias.map((e: any) => ({ tipo: e.tipo, referencia: e.referencia, descricao: e.descricao || null })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const enviar = () => {
    const p = passo
    if (p.tipo === 'analisar') acao('analisar', { procedente: p.procedente, analise: p.analise, custo: n(p.custo) }, () => setPasso(null))
    if (p.tipo === 'responder') acao('responder', { tratativa: p.tratativa, tratativa_descricao: p.tratativa_descricao, custo: n(p.custo) }, () => setPasso(null))
    if (p.tipo === 'encerrar') acao('encerrar', { aceite: p.aceite, observacao: p.observacao || null }, () => setPasso(null))
  }
  return (
    <>
      <div className="topo"><h1>Reclamações e garantia</h1>{pode('QUA_RECLAMACOES', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ cliente_id: '', produto_id: '', nota_venda: '', lote_id: '', serie: '', data_abertura: hoje(), descricao_falha: '', severidade: 'MEDIA', evidencias: [] }) }}>Nova reclamação</button>}</div>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="ABERTA,EM_ANALISE,RESPONDIDA">Em aberto</option><option value="">Todas</option>{['ENCERRADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <p className="muted">O prazo de resposta vem da severidade. Procedente exige evidência e abre NC com origem cliente; a tratativa (reparo, troca, devolução, crédito) é respondida e encerrada com o aceite do cliente. Recusa volta para análise.</p>
      {erro && !form && !passo && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Abertura</th><th>Cliente</th><th>Produto</th><th>NF venda</th><th>Lote / série</th><th>Severidade</th><th>Prazo resposta</th><th>Tratativa</th><th>NC</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}${r.atrasada ? ' alerta' : ''}`} onClick={() => abrir(r.id)}><td>{r.numero}</td><td>{dataBR(r.data_abertura)}</td><td>{r.cliente}</td><td>{r.produto}</td><td>{r.nota_venda}</td><td>{r.lote ?? r.serie}</td><td><Situacao s={r.severidade} /></td><td>{dataBR(r.prazo_resposta)}{r.atrasada && ' (atrasada)'}</td><td>{r.tratativa ?? ''}</td><td>{r.nc_numero ?? ''}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma reclamação.</div>}</div>
      {sel && <>
        <h2>Reclamação {sel.numero} · {sel.cliente}{sel.em_garantia !== null && (sel.em_garantia ? ' · em garantia' : ' · fora da garantia')}{sel.procedente !== null && (sel.procedente ? ' · procedente' : ' · improcedente')}</h2>
        <div className="botoes">
          {['ABERTA', 'EM_ANALISE'].includes(sel.status) && pode('QUA_RECLAMACOES', 'alterar') && <button onClick={() => { setAba('id'); setForm({ ...sel, lote_id: sel.lote_id ?? '', serie: sel.serie ?? '', evidencias: sel.evidencias.map((e: any) => ({ tipo: e.tipo, referencia: e.referencia, descricao: e.descricao ?? '' })) }) }}>Alterar</button>}
          {['ABERTA', 'EM_ANALISE'].includes(sel.status) && pode('QUA_RECLAMACOES', 'analisar') && <button onClick={() => setPasso({ tipo: 'analisar', procedente: true, analise: sel.analise ?? '', custo: '' })}>Analisar</button>}
          {sel.status === 'EM_ANALISE' && sel.procedente !== null && pode('QUA_RECLAMACOES', 'responder') && <button className="primario" onClick={() => setPasso({ tipo: 'responder', tratativa: sel.procedente ? 'REPARO' : 'IMPROCEDENTE', tratativa_descricao: '', custo: '' })}>Responder</button>}
          {sel.status === 'RESPONDIDA' && pode('QUA_RECLAMACOES', 'encerrar') && <button className="primario" onClick={() => setPasso({ tipo: 'encerrar', aceite: true, observacao: '' })}>Aceite do cliente</button>}
          {['ABERTA', 'EM_ANALISE'].includes(sel.status) && pode('QUA_RECLAMACOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p>{sel.descricao_falha}</p>
        {sel.analise && <p className="muted">Análise: {sel.analise}</p>}
        {sel.tratativa_descricao && <p className="muted">Tratativa ({sel.tratativa}): {sel.tratativa_descricao} · custo {brl(sel.custo)}{sel.aceite_observacao && ` · cliente: ${sel.aceite_observacao}`}</p>}
        <div className="tabela"><table><thead><tr><th>Tipo</th><th>Referência</th><th>Descrição</th></tr></thead>
          <tbody>{sel.evidencias.map((e: any) => <tr key={e.id}><td>{e.tipo}</td><td>{e.referencia}</td><td>{e.descricao}</td></tr>)}</tbody></table>
          {sel.evidencias.length === 0 && <div className="vazio">Sem evidências.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {passo && <Modal estreito titulo={`Reclamação ${sel.numero}`} onFechar={() => setPasso(null)}>
        {erro && <div className="erro">{erro}</div>}
        {passo.tipo === 'analisar' && <div className="form"><label className="check span4"><input type="checkbox" checked={passo.procedente} onChange={e => setPasso({ ...passo, procedente: e.target.checked })} /> Procedente</label>
          <label className="span4">Análise *<textarea rows={3} value={passo.analise} onChange={e => setPasso({ ...passo, analise: e.target.value })} /></label>
          <label className="span2">Custo estimado<input type="number" step="0.01" value={passo.custo} onChange={e => setPasso({ ...passo, custo: e.target.value })} /></label></div>}
        {passo.tipo === 'responder' && <div className="form"><label className="span2">Tratativa<Opcoes valor={passo.tratativa} onChange={v => setPasso({ ...passo, tratativa: v })} opcoes={['REPARO', 'TROCA', 'DEVOLUCAO', 'CREDITO', 'IMPROCEDENTE']} /></label>
          <label className="span2">Custo<input type="number" step="0.01" value={passo.custo} onChange={e => setPasso({ ...passo, custo: e.target.value })} /></label>
          <label className="span4">Descrição da tratativa *<textarea rows={3} value={passo.tratativa_descricao} onChange={e => setPasso({ ...passo, tratativa_descricao: e.target.value })} /></label></div>}
        {passo.tipo === 'encerrar' && <div className="form"><label className="check span4"><input type="checkbox" checked={passo.aceite} onChange={e => setPasso({ ...passo, aceite: e.target.checked })} /> Cliente aceitou a tratativa</label>
          <label className="span4">Observação<input value={passo.observacao} onChange={e => setPasso({ ...passo, observacao: e.target.value })} /></label></div>}
        <div className="botoes"><button onClick={() => setPasso(null)}>Cancelar</button><button className="primario" onClick={enviar}>Registrar</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Reclamação ${form.numero}` : 'Nova reclamação'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Identificação e operação'], ['ev', 'Evidências']]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' ? <div className="form">
          <label className="span2">Cliente *<Sel itens={cad.parceiros} value={form.cliente_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, cliente_id: v })} /></label>
          <label className="span2">Produto *<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v, lote_id: '' })} /></label>
          <label>Nota de venda *<input value={form.nota_venda} onChange={e => setForm({ ...form, nota_venda: e.target.value })} /></label>
          <label>Lote<Sel itens={lotes.filter(l => !form.produto_id || l.produto_id === Number(form.produto_id))} value={form.lote_id} rotulo={l => l.numero} onChange={v => setForm({ ...form, lote_id: v })} /></label>
          <label>Série<input value={form.serie} onChange={e => setForm({ ...form, serie: e.target.value })} /></label>
          <label>Abertura<input type="date" value={form.data_abertura ?? ''} onChange={e => setForm({ ...form, data_abertura: e.target.value })} /></label>
          <label>Severidade<Opcoes valor={form.severidade} onChange={v => setForm({ ...form, severidade: v })} opcoes={SEVERIDADES} /></label>
          <label className="span4">Descrição da falha *<textarea rows={3} value={form.descricao_falha} onChange={e => setForm({ ...form, descricao_falha: e.target.value })} /></label>
        </div> : <Grade cad={cad} linhas={form.evidencias} setLinhas={l => setForm({ ...form, evidencias: l })} nova={{ tipo: 'FOTO', referencia: '', descricao: '' }}
          colunas={[{ campo: 'tipo', rotulo: 'Tipo', opcoes: ['FOTO', 'DOCUMENTO', 'TESTE'] }, { campo: 'referencia', rotulo: 'Referência' }, { campo: 'descricao', rotulo: 'Descrição' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0268 Indicadores e melhorias ---------------------------------------------------------------------------------

export function IndicadoresQualidade() {
  const { pode } = useAuth()
  const { lista, carregar, erro, setErro } = useLista('/qualidade/indicadores')
  const [metricas, setMetricas] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [apurar, setApurar] = useState<any>(null)
  const [plano, setPlano] = useState<any>(null)
  useEffect(() => { api('/qualidade/metricas').then(setMetricas).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/qualidade/indicadores/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any, depois?: () => void) => tentar(() => api(`/qualidade/indicadores/${sel.id}/${caminho}`, { body }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/qualidade/indicadores/${form.id}` : '/qualidade/indicadores', { method: form.id ? 'PUT' : 'POST', body: {
    codigo: form.codigo, indicador: form.indicador, processo: form.processo, metrica: form.metrica, unidade: form.unidade, sentido: form.sentido, meta: Number(form.meta), ativo: form.ativo } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Indicadores e melhorias</h1>{pode('QUA_INDICADORES', 'incluir') && <button className="primario" onClick={() => setForm({ codigo: '', indicador: '', processo: '', metrica: 'NC_REGISTRADAS', unidade: 'un', sentido: 'MENOR_MELHOR', meta: 0, ativo: true })}>Novo indicador</button>}</div>
      <p className="muted">A apuração calcula a métrica do mês pelos documentos da qualidade (ou recebe o valor, se manual), compara com a meta e registra a variação e o custo da não qualidade. Competência fora da meta exige plano de melhoria, que pode abrir uma CAPA preventiva.</p>
      {erro && !form && !apurar && !plano && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Indicador</th><th>Processo</th><th>Métrica</th><th>Sentido</th><th className="num">Meta</th><th className="num">Último valor</th><th>Resultado</th><th className="num">Sem plano</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}${i.pendente_plano ? ' alerta' : ''}`} onClick={() => abrir(i.id)}><td>{i.codigo}</td><td>{i.indicador}{!i.ativo && ' (inativo)'}</td><td>{i.processo}</td><td>{i.descricao_metrica ?? i.metrica}</td><td>{i.sentido === 'MAIOR_MELHOR' ? 'maior melhor' : 'menor melhor'}</td><td className="num">{num(i.meta, 2)} {i.unidade}</td><td className="num">{i.ultimo_valor === null ? '' : num(i.ultimo_valor, 2)}</td><td><Situacao s={i.ultimo_resultado} /></td><td className="num">{i.pendente_plano || ''}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum indicador.</div>}</div>
      {sel && <>
        <h2>{sel.codigo} · {sel.indicador} · meta {num(sel.meta, 2)} {sel.unidade}</h2>
        <div className="botoes">
          {pode('QUA_INDICADORES', 'alterar') && <button onClick={() => setForm({ ...sel })}>Alterar</button>}
          {sel.ativo && pode('QUA_INDICADORES', 'apurar') && <button className="primario" onClick={() => setApurar({ competencia: hoje().slice(0, 8) + '01', valor: '' })}>Apurar competência</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Competência</th><th className="num">Valor</th><th className="num">Meta</th><th className="num">Variação</th><th>Resultado</th><th>Origem</th><th className="num">Custo não qualidade</th><th>Plano de melhoria</th><th /></tr></thead>
          <tbody>{sel.serie.map((s: any) => <tr key={s.id}><td>{String(s.competencia).slice(0, 7)}</td><td className="num">{num(s.valor, 2)}</td><td className="num">{num(s.meta, 2)}</td><td className="num">{num(s.variacao, 2)}</td><td><Situacao s={s.resultado} /></td><td>{s.origem}</td><td className="num">{brl(s.custo_nao_qualidade)}</td><td>{s.plano_melhoria}{s.capa_id && ` (CAPA id ${s.capa_id})`}</td>
            <td>{s.resultado === 'NAO_ATINGIDO' && !s.plano_melhoria && pode('QUA_INDICADORES', 'apurar') && <button className="pequeno" onClick={() => setPlano({ serie_id: s.id, plano_melhoria: '', abrir_capa: false })}>Plano</button>}</td></tr>)}</tbody></table>
          {sel.serie.length === 0 && <div className="vazio">Nenhuma competência apurada.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {apurar && <Modal estreito titulo={`Apurar ${sel.codigo}`} onFechar={() => setApurar(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span2">Competência<input type="month" value={apurar.competencia.slice(0, 7)} onChange={e => setApurar({ ...apurar, competencia: `${e.target.value}-01` })} /></label>
          {sel.metrica === 'MANUAL' && <label className="span2">Valor *<input type="number" step="any" value={apurar.valor} onChange={e => setApurar({ ...apurar, valor: e.target.value })} /></label>}</div>
        <div className="botoes"><button onClick={() => setApurar(null)}>Cancelar</button><button className="primario" onClick={() => acao('apurar', { competencia: apurar.competencia, valor: n(apurar.valor) }, () => setApurar(null))}>Apurar</button></div>
      </Modal>}
      {plano && <Modal estreito titulo="Plano de melhoria" onFechar={() => setPlano(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Plano de melhoria *<textarea rows={4} value={plano.plano_melhoria} onChange={e => setPlano({ ...plano, plano_melhoria: e.target.value })} /></label>
          <label className="check span4"><input type="checkbox" checked={plano.abrir_capa} onChange={e => setPlano({ ...plano, abrir_capa: e.target.checked })} /> Abrir CAPA preventiva</label></div>
        <div className="botoes"><button onClick={() => setPlano(null)}>Cancelar</button><button className="primario" onClick={() => acao(`serie/${plano.serie_id}/plano`, { plano_melhoria: plano.plano_melhoria, abrir_capa: plano.abrir_capa }, () => setPlano(null))}>Registrar</button></div>
      </Modal>}
      {form && <Modal titulo={form.id ? `Indicador ${form.codigo}` : 'Novo indicador'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label>Código *<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Indicador *<input value={form.indicador} onChange={e => setForm({ ...form, indicador: e.target.value })} /></label>
          <label className="span2">Processo *<input value={form.processo} onChange={e => setForm({ ...form, processo: e.target.value })} /></label>
          <label className="span2">Métrica<select value={form.metrica} onChange={e => setForm({ ...form, metrica: e.target.value })}>{metricas.map(m => <option key={m.metrica} value={m.metrica}>{m.descricao}</option>)}</select></label>
          <label>Unidade<input value={form.unidade} onChange={e => setForm({ ...form, unidade: e.target.value })} /></label>
          <label>Sentido<Opcoes valor={form.sentido} onChange={v => setForm({ ...form, sentido: v })} opcoes={['MENOR_MELHOR', 'MAIOR_MELHOR']} /></label>
          <label>Meta<input type="number" step="any" value={form.meta} onChange={e => setForm({ ...form, meta: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativo</label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}
