import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Abas, Kpi, Selecao, Situacao, n, tentar, useCadastrosCompras } from './compras_comum'
import { confirmar, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const INDICADORES: Record<string, string> = {
  REQUISICOES_EM_FILA: 'Requisições em fila', COTACOES_ABERTAS: 'Cotações abertas', OCS_NAO_ATENDIDAS: 'OCs não atendidas',
  ENTREGAS_ATRASADAS: 'Entregas atrasadas', SAVINGS_REALIZADOS: 'Savings realizados', APROVACOES_PENDENTES: 'Aprovações pendentes',
  VALOR_CONTRATADO: 'Valor contratado', VALOR_COMPRADO: 'Valor comprado',
}
const MOEDA = ['SAVINGS_REALIZADOS', 'VALOR_CONTRATADO', 'VALOR_COMPRADO']

// ---- Painel de compras (ERP-0037) -------------------------------------------------------

export function PainelCompras() {
  const { pode } = useAuth()
  const { categorias, fornecedores, usuarios } = useCadastrosCompras()
  const [filtro, setFiltro] = useState({ periodo: hoje().slice(0, 7), comprador_id: '', categoria_id: '', fornecedor_id: '' })
  const [dados, setDados] = useState<any | null>(null)
  const [metas, setMetas] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const qs = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v) as [string, string][])
    api(`/compras/painel?${qs}`).then(setDados).catch(e => setErro(e.message))
  }, [filtro])
  useEffect(carregar, [carregar])
  const fmt = (k: string, v: any) => v === null || v === undefined ? '—' : MOEDA.includes(k) ? brl(v) : num(v, 0)
  return (
    <>
      <div className="topo"><h1>Painel de compras</h1>
        {pode('CMP_PAINEL', 'alterar') && dados && <button onClick={() => setMetas(Object.fromEntries(dados.kpis.map((k: any) => [k.indicador, k.meta ?? ''])))}>Metas do período</button>}</div>
      <div className="filtros">
        <label>Período<input type="month" value={filtro.periodo} onChange={e => setFiltro({ ...filtro, periodo: e.target.value })} /></label>
        <label>Comprador<Selecao itens={usuarios} value={filtro.comprador_id} vazio="Todos" rotulo={u => u.nome} onChange={v => setFiltro({ ...filtro, comprador_id: v })} /></label>
        <label>Categoria<Selecao itens={categorias} value={filtro.categoria_id} vazio="Todas" rotulo={c => c.nome} onChange={v => setFiltro({ ...filtro, categoria_id: v })} /></label>
        <label>Fornecedor<Selecao itens={fornecedores} value={filtro.fornecedor_id} vazio="Todos" rotulo={f => f.nome} onChange={v => setFiltro({ ...filtro, fornecedor_id: v })} /></label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {dados && <>
        <div className="cards">{dados.kpis.map((k: any) => <Kpi key={k.indicador} rotulo={INDICADORES[k.indicador]} valor={fmt(k.indicador, k.realizado)} alerta={k.atingida === false} />)}</div>
        <h2>KPIs × metas</h2>
        <div className="tabela"><table>
          <thead><tr><th>Indicador</th><th>Período</th><th className="num">Meta</th><th className="num">Realizado</th><th>Situação</th></tr></thead>
          <tbody>{dados.kpis.map((k: any) => <tr key={k.indicador}><td>{INDICADORES[k.indicador]}</td><td>{k.periodo}</td>
            <td className="num">{fmt(k.indicador, k.meta)}</td><td className="num">{fmt(k.indicador, k.realizado)}</td>
            <td>{k.atingida === null ? <span className="muted">sem meta</span> : <Situacao s={k.atingida ? 'OK' : 'NOK'} />}</td></tr>)}</tbody>
        </table></div>
        <h2>Entregas atrasadas</h2>
        <div className="tabela"><table>
          <thead><tr><th>OC</th><th>Fornecedor</th><th>Prometida</th><th className="num">Valor</th></tr></thead>
          <tbody>{dados.atrasadas.map((o: any) => <tr key={o.id}><td>{o.numero}</td><td>{fornecedores.find(f => f.id === o.fornecedor_id)?.nome}</td><td>{dataBR(o.data_prometida)}</td><td className="num">{brl(o.valor_total)}</td></tr>)}</tbody>
        </table>{dados.atrasadas.length === 0 && <div className="vazio">Nenhuma entrega atrasada.</div>}</div>
        <h2>Fila de requisições aprovadas</h2>
        <div className="tabela"><table>
          <thead><tr><th>Nº</th><th>Título</th><th>Prioridade</th><th>Necessidade</th><th className="num">Estimado</th></tr></thead>
          <tbody>{dados.fila.map((r: any) => <tr key={r.id}><td>{r.numero}</td><td>{r.titulo}</td><td>{r.prioridade}</td><td>{dataBR(r.data_necessidade)}</td><td className="num">{brl(r.valor_estimado)}</td></tr>)}</tbody>
        </table></div>
      </>}
      {metas && <Modal estreito titulo={`Metas de ${filtro.periodo}`} onFechar={() => setMetas(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">{Object.keys(INDICADORES).map(k => <label key={k} className="span4">{INDICADORES[k]}
          <input type="number" min="0" step="0.01" value={metas[k]} onChange={e => setMetas({ ...metas, [k]: e.target.value })} /></label>)}</div>
        <div className="botoes"><button onClick={() => setMetas(null)}>Cancelar</button>
          <button className="primario" onClick={() => tentar(() => api('/compras/metas', { method: 'PUT', body: Object.entries(metas).filter(([, v]) => v !== '').map(([indicador, meta]) => ({ indicador, periodo: filtro.periodo, meta: Number(meta) })) }), setErro, () => { setMetas(null); carregar() })}>Salvar metas</button></div>
      </Modal>}
    </>
  )
}

// ---- Fila de requisições e consolidação (ERP-0038) -------------------------------------

export function FilaRequisicoes() {
  const { pode } = useAuth()
  const { categorias, usuarios, nomeUsuario } = useCadastrosCompras()
  const [linhas, setLinhas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ status: 'EM_APROVACAO,APROVADA,EM_COTACAO', categoria_id: '', comprador_id: '', prioridade: '' })
  const [marcadas, setMarcadas] = useState<number[]>([])
  const [atrib, setAtrib] = useState<any | null>(null)
  const [aberta, setAberta] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const qs = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v) as [string, string][])
    api<any[]>(`/compras/fila?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [filtro])
  useEffect(carregar, [carregar])
  const consolidar = async () => {
    const titulo = await pedirTexto('Título da requisição consolidada:')
    if (titulo) tentar(() => api('/compras/fila/consolidar', { body: { requisicoes: marcadas, titulo } }), setErro, () => { setMarcadas([]); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Fila de requisições</h1>
        {pode('CMP_TRIAGEM', 'consolidar') && <button className="primario" disabled={marcadas.length < 2} onClick={consolidar}>Consolidar selecionadas ({marcadas.length})</button>}</div>
      <div className="filtros">
        <label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}>
          <option value="EM_APROVACAO,APROVADA,EM_COTACAO">Na fila</option><option value="EM_APROVACAO">Em aprovação</option>
          <option value="APROVADA">Aprovadas (aguardando compra)</option><option value="EM_COTACAO">Em cotação</option>
          <option value="CONSOLIDADA,ATENDIDA,ORDEM_EMITIDA">Atendidas/consolidadas</option></select></label>
        <label>Categoria<Selecao itens={categorias} value={filtro.categoria_id} vazio="Todas" rotulo={c => c.nome} onChange={v => setFiltro({ ...filtro, categoria_id: v })} /></label>
        <label>Comprador<Selecao itens={usuarios} value={filtro.comprador_id} vazio="Todos" rotulo={u => u.nome} onChange={v => setFiltro({ ...filtro, comprador_id: v })} /></label>
        <label>Prioridade<select value={filtro.prioridade} onChange={e => setFiltro({ ...filtro, prioridade: e.target.value })}><option value="">Todas</option>{['URGENTE', 'ALTA', 'MEDIA', 'BAIXA'].map(p => <option key={p}>{p}</option>)}</select></label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th /><th>Nº</th><th>Título</th><th>Solicitante</th><th>Tipo</th><th>Prioridade</th><th>Necessária</th><th className="num">Itens</th><th className="num">Prazo (dias)</th><th>Comprador</th><th>Aprovador atual</th><th>Pendência</th><th>Situação</th><th /></tr></thead>
        <tbody>{linhas.map(r => (
          <tr key={r.id}>
            <td><input type="checkbox" disabled={r.status !== 'APROVADA'} checked={marcadas.includes(r.id)} onChange={e => setMarcadas(e.target.checked ? [...marcadas, r.id] : marcadas.filter(x => x !== r.id))} /></td>
            <td>{r.numero}</td><td className="clicavel" onClick={() => setAberta(r)}>{r.titulo}</td><td>{nomeUsuario(r.solicitante_id)}</td><td>{r.tipo_necessidade}</td>
            <td>{r.prioridade}</td><td>{dataBR(r.data_necessidade)}</td><td className="num">{r.quantidade_itens}</td>
            <td className={`num${r.prazo_atendimento_dias !== null && r.prazo_atendimento_dias < 3 ? ' alerta' : ''}`}>{r.prazo_atendimento_dias ?? '—'}</td>
            <td>{nomeUsuario(r.comprador_id)}</td><td>{r.aprovador_atual ?? ''}</td><td>{r.pendencia}</td><td><Situacao s={r.status} /></td>
            <td className="acoes">{pode('CMP_TRIAGEM', 'alterar') && <button className="pequeno" onClick={() => setAtrib({ id: r.id, comprador_id: r.comprador_id ?? '', prioridade: r.prioridade })}>Atribuir</button>}</td>
          </tr>))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Fila vazia.</div>}</div>
      {aberta && <Modal titulo={`Requisição ${aberta.numero} — ${aberta.titulo}`} onFechar={() => setAberta(null)}>
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Descrição</th><th className="num">Quantidade</th><th>Unidade</th></tr></thead>
          <tbody>{aberta.itens.map((i: any) => <tr key={i.id}><td>{i.produto_id ?? '—'}</td><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td><td>{i.unidade}</td></tr>)}</tbody></table></div>
      </Modal>}
      {atrib && <Modal estreito titulo="Atribuir comprador e prioridade" onFechar={() => setAtrib(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Comprador responsável<Selecao itens={usuarios} value={atrib.comprador_id} rotulo={u => u.nome} onChange={v => setAtrib({ ...atrib, comprador_id: v })} /></label>
          <label className="span4">Prioridade<select value={atrib.prioridade} onChange={e => setAtrib({ ...atrib, prioridade: e.target.value })}>{['URGENTE', 'ALTA', 'MEDIA', 'BAIXA'].map(p => <option key={p}>{p}</option>)}</select></label>
        </div>
        <div className="botoes"><button onClick={() => setAtrib(null)}>Cancelar</button>
          <button className="primario" onClick={() => tentar(() => api(`/compras/fila/${atrib.id}/atribuir`, { method: 'PUT', body: { comprador_id: n(atrib.comprador_id), prioridade: atrib.prioridade } }), setErro, () => { setAtrib(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Triagem e validação (ERP-0039) -----------------------------------------------------

const CRITERIOS = ['Especificação técnica completa', 'Centro de custo e natureza corretos', 'Quantidade compatível com o consumo', 'Prazo exequível']

export function Triagem() {
  const { pode } = useAuth()
  const { locais, usuarios } = useCadastrosCompras()
  const [linhas, setLinhas] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [analise, setAnalise] = useState<any | null>(null)
  const [form, setForm] = useState<any>({})
  const [contratos, setContratos] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/fila?status=APROVADA').then(setLinhas).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  useEffect(() => { api<any[]>('/compras/contratos?status=VIGENTE').then(setContratos).catch(() => undefined) }, [])
  const abrir = (r: any) => {
    setSel(r)
    setForm({ decisao: 'COMPRAR', motivo_devolucao: '', alternativa: '', local_id: '', contrato_id: '', comprador_id: r.comprador_id ?? '',
      checklist: CRITERIOS.map(c => ({ criterio: c, resultado: 'OK', observacao: '' })) })
    api(`/compras/triagem/${r.id}`).then(setAnalise).catch(e => setErro(e.message))
  }
  const salvar = () => tentar(() => api(`/compras/triagem/${sel.id}`, { body: {
    decisao: form.decisao, checklist: form.checklist.map((c: any) => ({ ...c, observacao: c.observacao || null })),
    motivo_devolucao: form.motivo_devolucao || null, alternativa: form.alternativa || null, local_id: n(form.local_id),
    contrato_id: n(form.contrato_id), comprador_id: n(form.comprador_id),
  } }), setErro, () => { setSel(null); setAnalise(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Triagem e validação</h1></div>
      <p className="muted">Requisições aprovadas aguardando a decisão do comprador: comprar (RFQ/cotação), atender pelo estoque, usar contrato vigente ou devolver ao solicitante.</p>
      {erro && !sel && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Título</th><th>Categoria</th><th>Prioridade</th><th>Necessária</th><th className="num">Estimado</th><th>Triagem</th><th /></tr></thead>
        <tbody>{linhas.map(r => <tr key={r.id}><td>{r.numero}</td><td>{r.titulo}</td><td>{r.categoria}</td><td>{r.prioridade}</td><td>{dataBR(r.data_necessidade)}</td>
          <td className="num">{brl(r.valor_estimado)}</td><td><Situacao s={r.triagem} /></td>
          <td className="acoes">{pode('CMP_TRIAGEM', 'triar') && <button className="pequeno primario" onClick={() => abrir(r)}>Triar</button>}</td></tr>)}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Nenhuma requisição aguardando triagem.</div>}</div>
      {sel && <Modal largo titulo={`Triagem da requisição ${sel.numero} — ${sel.titulo}`} onFechar={() => setSel(null)}>
        {erro && <div className="erro">{erro}</div>}
        {analise && <>
          <div className="cards">
            <Kpi rotulo="Necessidade elegível" valor={analise.necessidade_elegivel ? 'Sim' : 'Não'} alerta={!analise.necessidade_elegivel} />
            <Kpi rotulo="Verificação de orçamento" valor={analise.orcamento.situacao.replace(/_/g, ' ')} alerta={analise.orcamento.situacao === 'INSUFICIENTE'} />
            <Kpi rotulo="Contrato vigente" valor={analise.contrato_vigente ? 'Sim' : 'Não'} />
            <Kpi rotulo="Prazo de atendimento" valor={analise.prazo_atendimento_dias === null ? '—' : `${analise.prazo_atendimento_dias} dias`} />
          </div>
          <p className="muted">{analise.orcamento.texto}</p>
          <div className="tabela"><table>
            <thead><tr><th>Item</th><th>Descrição</th><th className="num">Qtd.</th><th className="num">Saldo em estoque</th><th>Produto homologado</th><th>Contratos</th></tr></thead>
            <tbody>{analise.itens.map((i: any) => <tr key={i.id}><td>{i.item}</td><td>{i.descricao}</td><td className="num">{num(i.a_comprar, 2)} {i.unidade}</td>
              <td className="num">{i.saldo_estoque === null ? '—' : num(i.saldo_estoque, 2)}</td><td>{i.produto_homologado ? 'Sim' : 'Não'}</td>
              <td>{i.contratos.map((c: any) => c.numero).join(', ')}</td></tr>)}</tbody>
          </table></div>
        </>}
        <h2>Checklist</h2>
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Resultado</th><th>Observação</th></tr></thead>
          <tbody>{form.checklist?.map((c: any, i: number) => {
            const set = (k: string, v: string) => setForm({ ...form, checklist: form.checklist.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td>{c.criterio}</td><td><select value={c.resultado} onChange={e => set('resultado', e.target.value)}><option>OK</option><option>NOK</option><option>NA</option></select></td>
              <td><input value={c.observacao} onChange={e => set('observacao', e.target.value)} style={{ width: '100%' }} /></td></tr>
          })}</tbody></table></div>
        <div className="form">
          <label className="span2">Decisão do comprador *<select value={form.decisao} onChange={e => setForm({ ...form, decisao: e.target.value })}>
            <option value="COMPRAR">Comprar (RFQ/cotação)</option><option value="ATENDER_ESTOQUE">Atender pelo estoque</option>
            <option value="CONTRATO">Atender por contrato vigente</option><option value="DEVOLVER">Devolver ao solicitante</option></select></label>
          <label className="span2">Comprador responsável<Selecao itens={usuarios} value={form.comprador_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, comprador_id: v })} /></label>
          {form.decisao === 'ATENDER_ESTOQUE' && <label className="span2">Local de estoque *<Selecao itens={locais} value={form.local_id} rotulo={l => `${l.codigo} ${l.descricao}`} onChange={v => setForm({ ...form, local_id: v })} /></label>}
          {form.decisao === 'CONTRATO' && <label className="span2">Contrato vigente *<Selecao itens={contratos} value={form.contrato_id} rotulo={c => `${c.numero} · ${c.fornecedor}`} onChange={v => setForm({ ...form, contrato_id: v })} /></label>}
          {form.decisao === 'DEVOLVER' && <label className="span4">Motivo da devolução *<input maxLength={255} value={form.motivo_devolucao} onChange={e => setForm({ ...form, motivo_devolucao: e.target.value })} /></label>}
          <label className="span4">Alternativa de atendimento / justificativa<input maxLength={255} value={form.alternativa} onChange={e => setForm({ ...form, alternativa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setSel(null)}>Cancelar</button><button className="primario" onClick={async () => (await confirmar('Registrar a decisão de triagem?')) && salvar()}>Registrar decisão</button></div>
      </Modal>}
    </>
  )
}

// ---- Categorias de compra ---------------------------------------------------------------

export function CategoriasCompra() {
  const { pode } = useAuth()
  const { usuarios, nomeUsuario } = useCadastrosCompras()
  const [linhas, setLinhas] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/categorias').then(setLinhas).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const salvar = () => {
    const corpo = { ...form, comprador_id: n(form.comprador_id), minimo_fornecedores: Number(form.minimo_fornecedores), tolerancia_preco: Number(form.tolerancia_preco), tolerancia_recebimento: Number(form.tolerancia_recebimento), documentos_exigidos: form.documentos_exigidos || null, estrategia: form.estrategia || null }
    delete corpo.id
    tentar(() => form.id ? api(`/compras/categorias/${form.id}`, { method: 'PUT', body: corpo }) : api('/compras/categorias', { body: corpo }), setErro, () => { setForm(null); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Categorias de compra</h1>
        {pode('CMP_CATEGORIAS', 'incluir') && <button className="primario" onClick={() => setForm({ codigo: '', nome: '', comprador_id: '', estrategia: '', minimo_fornecedores: 1, exige_homologacao: false, documentos_exigidos: '', tolerancia_preco: 0, tolerancia_recebimento: 0, ativo: true })}>Nova categoria</button>}</div>
      <p className="muted">A categoria define o comprador, a estratégia de sourcing, o mínimo de convidados na RFQ, a homologação exigida e as tolerâncias das três vias.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Nome</th><th>Comprador</th><th className="num">Mín. fornecedores</th><th>Homologação</th><th>Documentos</th><th className="num">Tol. preço</th><th className="num">Tol. receb.</th><th>Ativa</th><th /></tr></thead>
        <tbody>{linhas.map(c => <tr key={c.id}><td>{c.codigo}</td><td>{c.nome}</td><td>{nomeUsuario(c.comprador_id)}</td><td className="num">{c.minimo_fornecedores}</td>
          <td>{c.exige_homologacao ? 'Exigida' : '—'}</td><td>{c.documentos_exigidos}</td><td className="num">{num(c.tolerancia_preco)}%</td><td className="num">{num(c.tolerancia_recebimento)}%</td>
          <td>{c.ativo ? 'Sim' : 'Não'}</td><td className="acoes">{pode('CMP_CATEGORIAS', 'alterar') && <button className="pequeno" onClick={() => setForm({ ...c, comprador_id: c.comprador_id ?? '', estrategia: c.estrategia ?? '', documentos_exigidos: c.documentos_exigidos ?? '' })}>Editar</button>}</td></tr>)}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Nenhuma categoria.</div>}</div>
      {form && <Modal titulo={form.id ? `Categoria ${form.codigo}` : 'Nova categoria'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <form onSubmit={e => { e.preventDefault(); salvar() }}><div className="form">
          <label className="span1">Código *<input required maxLength={20} value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Nome *<input required maxLength={80} value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label className="span2">Comprador responsável<Selecao itens={usuarios} value={form.comprador_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, comprador_id: v })} /></label>
          <label className="span1">Mín. fornecedores na RFQ<input type="number" min={1} value={form.minimo_fornecedores} onChange={e => setForm({ ...form, minimo_fornecedores: e.target.value })} /></label>
          <label className="check span1"><input type="checkbox" checked={form.exige_homologacao} onChange={e => setForm({ ...form, exige_homologacao: e.target.checked })} /> Exige homologação</label>
          <label className="span4">Documentos exigidos (separados por vírgula)<input maxLength={300} placeholder="CND_FEDERAL, FGTS, CONTRATO_SOCIAL" value={form.documentos_exigidos} onChange={e => setForm({ ...form, documentos_exigidos: e.target.value })} /></label>
          <label className="span2">Tolerância de preço na nota (%)<input type="number" min={0} step="0.01" value={form.tolerancia_preco} onChange={e => setForm({ ...form, tolerancia_preco: e.target.value })} /></label>
          <label className="span2">Tolerância de recebimento a maior (%)<input type="number" min={0} step="0.01" value={form.tolerancia_recebimento} onChange={e => setForm({ ...form, tolerancia_recebimento: e.target.value })} /></label>
          <label className="span4">Estratégia<textarea rows={3} value={form.estrategia} onChange={e => setForm({ ...form, estrategia: e.target.value })} /></label>
          <label className="check span4"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativa</label>
        </div><div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button type="submit" className="primario">Salvar</button></div></form>
      </Modal>}
    </>
  )
}

// ---- RFQ (ERP-0040) ---------------------------------------------------------------------

function useRfqs(status?: string) {
  const [rfqs, setRfqs] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`/compras/rfqs${status ? `?status=${status}` : ''}`).then(setRfqs).catch(e => setErro(e.message)) }, [status])
  useEffect(carregar, [carregar])
  return { rfqs, carregar, erro, setErro }
}

export function Rfqs() {
  const { pode } = useAuth()
  const { fornecedores, usuarios } = useCadastrosCompras()
  const { rfqs, carregar, erro, setErro } = useRfqs()
  const [reqs, setReqs] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [aba, setAba] = useState('id')
  useEffect(() => { api<any[]>('/compras/requisicoes?status=APROVADA,EM_COTACAO').then(setReqs).catch(() => undefined) }, [])
  const novo = () => { setAba('id'); setForm({ requisicao_id: '', prazo_resposta: hoje(7), especificacao_tecnica: '', condicoes_comerciais: '', modelo_proposta: '', moeda: 'BRL', anexos: '', peso_preco: 70, peso_prazo: 20, peso_qualidade: 10, taxa_financeira_mensal: 1, recupera_icms: true, max_rodadas: 3, comprador_id: '', fornecedores: [], emails: {} }) }
  const editar = (r: any) => { setAba('id'); setForm({ ...r, comprador_id: r.comprador_id ?? '', condicoes_comerciais: r.condicoes_comerciais ?? '', modelo_proposta: r.modelo_proposta ?? '', anexos: r.anexos ?? '', fornecedores: r.convidados.map((c: any) => c.fornecedor_id), emails: Object.fromEntries(r.convidados.map((c: any) => [c.fornecedor_id, c.email ?? ''])) }) }
  const salvar = () => {
    const corpo = { requisicao_id: Number(form.requisicao_id), prazo_resposta: form.prazo_resposta, especificacao_tecnica: form.especificacao_tecnica,
      condicoes_comerciais: form.condicoes_comerciais || null, modelo_proposta: form.modelo_proposta || null, moeda: form.moeda, anexos: form.anexos || null,
      peso_preco: Number(form.peso_preco), peso_prazo: Number(form.peso_prazo), peso_qualidade: Number(form.peso_qualidade),
      taxa_financeira_mensal: Number(form.taxa_financeira_mensal), recupera_icms: !!form.recupera_icms, max_rodadas: Number(form.max_rodadas),
      comprador_id: n(form.comprador_id), fornecedores: form.fornecedores, emails: Object.fromEntries(Object.entries(form.emails).filter(([, v]) => v)) }
    tentar(() => form.id ? api(`/compras/rfqs/${form.id}`, { method: 'PUT', body: corpo }) : api('/compras/rfqs', { body: corpo }), setErro, () => { setForm(null); carregar() })
  }
  const acao = (r: any, caminho: string, corpo?: any) => tentar(() => api(`/compras/rfqs/${r.id}/${caminho}`, { body: corpo ?? {} }), setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Solicitação de cotação (RFQ)</h1>{pode('CMP_RFQ', 'incluir') && <button className="primario" onClick={novo}>Nova RFQ</button>}</div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>RFQ</th><th>Requisição</th><th>Prazo resposta</th><th>Moeda</th><th>Convidados</th><th className="num">Propostas</th><th>Rodada</th><th>Situação</th><th /></tr></thead>
        <tbody>{rfqs.map(r => <tr key={r.id}><td>{r.numero}</td><td>{r.requisicao_numero} · {r.requisicao_titulo}</td><td>{dataBR(r.prazo_resposta)}</td><td>{r.moeda}</td>
          <td>{r.convidados.map((c: any) => `${c.fornecedor} (${c.status_resposta})`).join('; ')}</td><td className="num">{r.propostas}</td><td>{r.rodada_atual}/{r.max_rodadas}</td><td><Situacao s={r.status} /></td>
          <td className="acoes">
            {r.status === 'RASCUNHO' && pode('CMP_RFQ', 'alterar') && <button className="pequeno" onClick={() => editar(r)}>Editar</button>}
            {r.status === 'RASCUNHO' && pode('CMP_RFQ', 'enviar') && <button className="pequeno primario" onClick={async () => (await confirmar('Enviar o convite aos fornecedores?')) && acao(r, 'enviar')}>Enviar</button>}
            {!['ADJUDICADA', 'CANCELADA'].includes(r.status) && pode('CMP_RFQ', 'cancelar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento:'); if (m) acao(r, 'cancelar', { motivo: m }) }}>Cancelar</button>}
          </td></tr>)}</tbody>
      </table>{rfqs.length === 0 && <div className="vazio">Nenhuma RFQ.</div>}</div>
      {form && <Modal largo titulo={form.id ? `RFQ ${form.numero}` : 'Nova RFQ'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas ativa={aba} onTrocar={setAba} abas={[['id', 'Identificação'], ['valores', 'Critérios e valores'], ['arquivos', 'Arquivos'], ['convidados', 'Fornecedores convidados']]} />
        {aba === 'id' && <div className="form">
          <label className="span2">Requisição origem *<Selecao required itens={reqs} value={form.requisicao_id} rotulo={r => `${r.numero} · ${r.titulo}`} onChange={v => setForm({ ...form, requisicao_id: v })} /></label>
          <label className="span1">Prazo de resposta *<input type="date" value={form.prazo_resposta} onChange={e => setForm({ ...form, prazo_resposta: e.target.value })} /></label>
          <label className="span1">Comprador<Selecao itens={usuarios} value={form.comprador_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, comprador_id: v })} /></label>
          <label className="span4">Especificação técnica *<textarea rows={3} value={form.especificacao_tecnica} onChange={e => setForm({ ...form, especificacao_tecnica: e.target.value })} /></label>
          <label className="span4">Condições comerciais<textarea rows={2} value={form.condicoes_comerciais} onChange={e => setForm({ ...form, condicoes_comerciais: e.target.value })} /></label>
          <label className="span2">Modelo de proposta<input maxLength={60} value={form.modelo_proposta} onChange={e => setForm({ ...form, modelo_proposta: e.target.value })} /></label>
        </div>}
        {aba === 'valores' && <div className="form">
          <label className="span1">Moeda *<select value={form.moeda} onChange={e => setForm({ ...form, moeda: e.target.value })}>{['BRL', 'USD', 'EUR'].map(m => <option key={m}>{m}</option>)}</select></label>
          <label className="span1">Peso preço<input type="number" value={form.peso_preco} onChange={e => setForm({ ...form, peso_preco: e.target.value })} /></label>
          <label className="span1">Peso prazo<input type="number" value={form.peso_prazo} onChange={e => setForm({ ...form, peso_prazo: e.target.value })} /></label>
          <label className="span1">Peso qualidade<input type="number" value={form.peso_qualidade} onChange={e => setForm({ ...form, peso_qualidade: e.target.value })} /></label>
          <label className="span2">Taxa financeira (% a.m., valor presente)<input type="number" step="0.01" value={form.taxa_financeira_mensal} onChange={e => setForm({ ...form, taxa_financeira_mensal: e.target.value })} /></label>
          <label className="span1">Máx. rodadas<input type="number" min={1} value={form.max_rodadas} onChange={e => setForm({ ...form, max_rodadas: e.target.value })} /></label>
          <label className="check span1"><input type="checkbox" checked={form.recupera_icms} onChange={e => setForm({ ...form, recupera_icms: e.target.checked })} /> Recupera ICMS</label>
        </div>}
        {aba === 'arquivos' && <div className="form"><label className="span4">Anexos (nomes/referências)<input maxLength={500} value={form.anexos} onChange={e => setForm({ ...form, anexos: e.target.value })} /></label></div>}
        {aba === 'convidados' && <div className="tabela"><table><thead><tr><th /><th>Fornecedor</th><th>E-mail do convite</th></tr></thead>
          <tbody>{fornecedores.map(f => { const marcado = form.fornecedores.includes(f.id); return <tr key={f.id}>
            <td><input type="checkbox" checked={marcado} onChange={e => setForm({ ...form, fornecedores: e.target.checked ? [...form.fornecedores, f.id] : form.fornecedores.filter((x: number) => x !== f.id) })} /></td>
            <td>{f.nome}</td><td>{marcado && <input value={form.emails[f.id] ?? f.email ?? ''} onChange={e => setForm({ ...form, emails: { ...form.emails, [f.id]: e.target.value } })} />}</td></tr> })}</tbody></table></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar rascunho</button></div>
      </Modal>}
    </>
  )
}

// ---- Propostas recebidas (ERP-0041) -------------------------------------------------------

export function Propostas() {
  const { pode } = useAuth()
  const { condicoes } = useCadastrosCompras()
  const { rfqs, carregar: recarregarRfqs } = useRfqs('ENVIADA,EM_NEGOCIACAO,ADJUDICADA')
  const [rfqId, setRfqId] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [aba, setAba] = useState('id')
  const [erro, setErro] = useState('')
  const rfq = rfqs.find(r => String(r.id) === rfqId)
  const carregar = useCallback(() => { api<any[]>(`/compras/propostas?todas=true${rfqId ? `&rfq_id=${rfqId}` : ''}`).then(setLista).catch(e => setErro(e.message)) }, [rfqId])
  useEffect(carregar, [carregar])
  const nova = () => { setAba('id'); setForm({ fornecedor_id: '', condicao_pagamento_id: '', forma_pagamento: 'Boleto', prazo_entrega_dias: 7, valor_frete: 0, validade: hoje(30), moeda: rfq?.moeda ?? 'BRL', condicoes_garantia: '', arquivo_nome: '', observacao: '', itens: rfq.itens.map((i: any) => ({ requisicao_item_id: i.id, descricao: i.descricao, quantidade: i.quantidade, preco_unitario: '', aliquota_ipi: 0, aliquota_icms: 0 })) }) }
  const salvar = () => tentar(() => api(`/compras/rfqs/${rfqId}/propostas`, { body: {
    ...form, fornecedor_id: Number(form.fornecedor_id), condicao_pagamento_id: n(form.condicao_pagamento_id), prazo_entrega_dias: Number(form.prazo_entrega_dias), valor_frete: Number(form.valor_frete),
    condicoes_garantia: form.condicoes_garantia || null, arquivo_nome: form.arquivo_nome || null, observacao: form.observacao || null,
    itens: form.itens.map((i: any) => ({ requisicao_item_id: i.requisicao_item_id, preco_unitario: Number(i.preco_unitario || 0), aliquota_ipi: Number(i.aliquota_ipi || 0), aliquota_icms: Number(i.aliquota_icms || 0) })),
  } }), setErro, () => { setForm(null); carregar(); recarregarRfqs() })
  const convidados = rfq?.convidados.filter((c: any) => c.status_resposta === 'CONVIDADO') ?? []
  return (
    <>
      <div className="topo"><h1>Propostas recebidas</h1>
        {rfq?.status === 'ENVIADA' && pode('CMP_RFQ', 'alterar') && <button className="primario" onClick={nova}>Registrar proposta</button>}</div>
      <div className="filtros"><label>RFQ<Selecao itens={rfqs} value={rfqId} vazio="Todas" rotulo={r => `${r.numero} · ${r.requisicao_titulo} (${r.status})`} onChange={setRfqId} /></label></div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>RFQ</th><th>Fornecedor</th><th>Rodada</th><th className="num">Prazo</th><th>Validade</th><th>Pagamento</th><th className="num">Frete</th><th className="num">IPI</th><th className="num">Total c/ IPI</th><th>Situação</th><th /></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className={c.vencedora ? 'selecionada' : ''}><td>{c.rfq_id}</td><td>{c.vencedora && '★ '}{c.fornecedor}</td><td>{c.rodada}</td><td className="num">{c.prazo_entrega_dias}d</td>
          <td className={c.expirada ? 'alerta' : ''}>{dataBR(c.validade)}{c.expirada && ' (expirada)'}</td><td>{c.forma_pagamento}</td><td className="num">{brl(c.valor_frete)}</td><td className="num">{brl(c.valor_ipi)}</td>
          <td className="num">{brl(c.total_com_ipi)}</td><td><Situacao s={c.situacao} /></td>
          <td className="acoes">{c.situacao === 'VALIDA' && pode('CMP_RFQ', 'alterar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo da desclassificação:'); if (m) tentar(() => api(`/compras/rfqs/${c.rfq_id}/propostas/${c.id}/desclassificar`, { body: { motivo: m } }), setErro, carregar) }}>Desclassificar</button>}</td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma proposta.</div>}</div>
      {rfq && rfq.status !== 'ADJUDICADA' && convidados.length > 0 && pode('CMP_RFQ', 'alterar') && <div className="botoes">{convidados.map((c: any) =>
        <button key={c.id} className="pequeno" onClick={async () => { const m = await pedirTexto(`Motivo da recusa de ${c.fornecedor}:`); if (m) tentar(() => api(`/compras/rfqs/${rfqId}/declinar`, { body: { fornecedor_id: c.fornecedor_id, motivo: m } }), setErro, recarregarRfqs) }}>{c.fornecedor} declinou</button>)}</div>}
      {form && <Modal largo titulo={`Proposta para a RFQ ${rfq.numero}`} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas ativa={aba} onTrocar={setAba} abas={[['id', 'Identificação'], ['fin', 'Financeiro e fiscal'], ['itens', 'Itens cotados']]} />
        {aba === 'id' && <div className="form">
          <label className="span2">Fornecedor convidado *<Selecao required itens={convidados.map((c: any) => ({ id: c.fornecedor_id, nome: c.fornecedor }))} value={form.fornecedor_id} rotulo={f => f.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label className="span1">Prazo de entrega (dias) *<input type="number" min={0} value={form.prazo_entrega_dias} onChange={e => setForm({ ...form, prazo_entrega_dias: e.target.value })} /></label>
          <label className="span1">Validade *<input type="date" value={form.validade} onChange={e => setForm({ ...form, validade: e.target.value })} /></label>
          <label className="span1">Frete *<input type="number" step="0.01" min={0} value={form.valor_frete} onChange={e => setForm({ ...form, valor_frete: e.target.value })} /></label>
          <label className="span3">Condições de garantia<input maxLength={255} value={form.condicoes_garantia} onChange={e => setForm({ ...form, condicoes_garantia: e.target.value })} /></label>
          <label className="span2">Arquivo da cotação<input maxLength={150} value={form.arquivo_nome} onChange={e => setForm({ ...form, arquivo_nome: e.target.value })} /></label>
          <label className="span2">Observação<input maxLength={255} value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>}
        {aba === 'fin' && <div className="form">
          <label className="span2">Forma de pagamento *<input maxLength={40} value={form.forma_pagamento} onChange={e => setForm({ ...form, forma_pagamento: e.target.value })} /></label>
          <label className="span2">Condição de pagamento<Selecao itens={condicoes} value={form.condicao_pagamento_id} rotulo={c => `${c.codigo} ${c.descricao}`} onChange={v => setForm({ ...form, condicao_pagamento_id: v })} /></label>
          <label className="span1">Moeda<input value={form.moeda} disabled /></label>
        </div>}
        {aba === 'itens' && <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd.</th><th className="num">Preço *</th><th className="num">IPI %</th><th className="num">ICMS %</th><th className="num">Total</th></tr></thead>
          <tbody>{form.itens.map((i: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td>
              {['preco_unitario', 'aliquota_ipi', 'aliquota_icms'].map(c => <td key={c} className="num"><input type="number" step="0.0001" min={0} value={i[c]} onChange={e => set(c, e.target.value)} style={{ width: 100, textAlign: 'right' }} /></td>)}
              <td className="num">{brl(Number(i.quantidade) * Number(i.preco_unitario || 0))}</td></tr> })}</tbody></table></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Registrar proposta</button></div>
      </Modal>}
    </>
  )
}

// ---- Mapa comparativo (ERP-0042) ----------------------------------------------------------

export function MapaComparativo() {
  const { pode } = useAuth()
  const { rfqs, carregar: recarregar } = useRfqs('ENVIADA,EM_NEGOCIACAO,ADJUDICADA')
  const [rfqId, setRfqId] = useState('')
  const [mapa, setMapa] = useState<any | null>(null)
  const [escolha, setEscolha] = useState<any>({ modo: 'unica', cotacao_id: '', itens: {}, justificativa: '' })
  const [erro, setErro] = useState('')
  const [tec, setTec] = useState<any | null>(null)
  const carregar = useCallback(() => { if (rfqId) api(`/compras/rfqs/${rfqId}/mapa`).then(m => { setMapa(m); setEscolha((e: any) => ({ ...e, cotacao_id: e.cotacao_id || m.melhor_cotacao_id || '' })) }).catch(e => setErro(e.message)) }, [rfqId])
  useEffect(carregar, [carregar])
  const adjudicar = () => tentar(() => api(`/compras/rfqs/${rfqId}/adjudicar`, { body: escolha.modo === 'unica'
    ? { cotacao_id: Number(escolha.cotacao_id), justificativa: escolha.justificativa }
    : { itens: Object.entries(escolha.itens).map(([k, v]) => ({ requisicao_item_id: Number(k), cotacao_id: Number(v) })), justificativa: escolha.justificativa } }),
  setErro, () => { carregar(); recarregar() })
  return (
    <>
      <div className="topo"><h1>Mapa comparativo</h1></div>
      <div className="filtros"><label>RFQ<Selecao itens={rfqs} value={rfqId} vazio="Selecione" rotulo={r => `${r.numero} · ${r.requisicao_titulo} (${r.status})`} onChange={v => { setRfqId(v); setMapa(null) }} /></label></div>
      {erro && <div className="erro">{erro}</div>}
      {!rfqId && <div className="card vazio orientacao">Escolha uma solicitação de cotação (RFQ) acima para comparar as propostas dos fornecedores lado a lado.</div>}{/* claude-2: orientação enquanto nada foi escolhido */}
      {mapa && mapa.envelope_fechado && <div className="aviso">Envelope fechado: preços ocultos até a abertura autorizada (depois do prazo de resposta, ou antes com justificativa de quem aprova).
        {pode('CMP_RFQ', 'alterar') && <button className="pequeno" style={{ marginLeft: 8 }} onClick={async () => { const j = window.prompt('Justificativa (obrigatória antes do prazo)') ?? ''; tentar(() => api(`/compras/rfqs/${rfqId}/abrir-envelope`, { body: { justificativa: j } }), setErro, carregar) }}>Abrir envelope</button>}</div>}
      {mapa && !mapa.envelope_fechado && mapa.propostas.length === 0 && mapa.status === 'ENVIADA' && pode('CMP_RFQ', 'alterar') &&
        <div className="botoes"><button className="pequeno" onClick={() => tentar(() => api(`/compras/rfqs/${rfqId}/envelope-fechado`, { method: 'POST' }), setErro, carregar)}>Fechar envelope (antes da primeira proposta)</button></div>}
      {mapa && <>
        <p className="muted">Proposta tecnicamente não conforme não pontua nem é adjudicada, mesmo com o menor preço.</p>
        <p className="muted">Preço líquido = itens + IPI + frete − crédito de ICMS{mapa.criterios.recupera_icms ? '' : ' (sem crédito)'}, trazido a valor presente a {num(mapa.criterios.taxa_financeira_mensal)}% a.m. pelo prazo médio de pagamento.
          Pontuação: preço {mapa.criterios.preco} · prazo {mapa.criterios.prazo} · qualidade {mapa.criterios.qualidade}. Proposta expirada ou de fornecedor bloqueado não pontua.</p>
        <div className="cards">
          <Kpi rotulo="Menor preço comparado" valor={brl(mapa.menor_preco)} />
          <Kpi rotulo="Economia potencial (maior − menor)" valor={brl(mapa.economia_potencial)} />
          <Kpi rotulo="Economia sobre o estimado" valor={brl(mapa.economia_sobre_estimado)} alerta={mapa.economia_sobre_estimado < 0} />
          <Kpi rotulo="Rodada" valor={mapa.rodada_atual} />
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Fornecedor</th><th>Rod.</th><th className="num">Preço base</th><th className="num">IPI</th><th className="num">Frete</th><th className="num">Crédito ICMS</th><th className="num">Líquido</th><th className="num">Pag. (dias)</th><th className="num">Líquido comparado</th><th className="num">Entrega</th><th className="num">Qualidade</th><th className="num">Pontuação</th><th>Observação</th></tr></thead>
          <tbody>{mapa.propostas.map((l: any) => <tr key={l.cotacao_id} className={l.cotacao_id === mapa.melhor_cotacao_id ? 'selecionada' : ''}>
            <td>{l.vencedora && '★ '}{l.fornecedor}</td><td>{l.rodada}</td><td className="num">{brl(l.preco_base)}</td><td className="num">{brl(l.ipi)}</td><td className="num">{brl(l.frete)}</td>
            <td className="num">{brl(l.credito_icms)}</td><td className="num">{brl(l.preco_liquido)}</td><td className="num">{l.prazo_pagamento_dias}</td><td className="num"><strong>{brl(l.preco_liquido_comparado)}</strong></td>
            <td className="num">{l.prazo_entrega_dias}d</td><td className="num">{num(l.qualidade, 0)}</td><td className="num">{l.pontuacao ?? '—'}</td>
            <td>{l.expirada && <span className="erro">expirada</span>} {l.bloqueio}
              {l.avaliacao_tecnica && <span className={`status ${l.avaliacao_tecnica === 'CONFORME' ? 'ATIVO' : 'CANCELADO'}`}> {rotuloCodigo(l.avaliacao_tecnica)}</span>}
              {mapa.status !== 'ADJUDICADA' && pode('CMP_RFQ', 'alterar') && <button className="pequeno" onClick={() => setTec({ cotacao_id: l.cotacao_id, fornecedor: l.fornecedor, resultado: 'CONFORME', parecer: '' })}>Avaliação técnica</button>}</td></tr>)}</tbody>
        </table></div>
        <h2>Comparativo por item</h2>
        <div className="tabela"><table>
          <thead><tr><th>Item</th><th className="num">Qtd.</th>{mapa.propostas.map((l: any) => <th key={l.cotacao_id} className="num">{l.fornecedor}</th>)}{escolha.modo === 'item' && <th>Escolha</th>}</tr></thead>
          <tbody>{mapa.itens.map((i: any) => <tr key={i.requisicao_item_id}><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)} {i.unidade}</td>
            {mapa.propostas.map((l: any) => { const c = i.propostas.find((x: any) => x.cotacao_id === l.cotacao_id)
              return <td key={l.cotacao_id} className="num" style={c && c.preco === i.menor_preco ? { fontWeight: 600 } : undefined}>{c ? <>{brl(c.preco)}<br /><small className="muted">IPI {num(c.aliquota_ipi)}% · ICMS {num(c.aliquota_icms)}% · frete {brl(c.frete_alocado)}</small></> : '—'}</td> })}
            {escolha.modo === 'item' && <td><select value={escolha.itens[i.requisicao_item_id] ?? ''} onChange={e => setEscolha({ ...escolha, itens: { ...escolha.itens, [i.requisicao_item_id]: e.target.value } })}><option value="" />{i.propostas.map((c: any) => <option key={c.cotacao_id} value={c.cotacao_id}>{mapa.propostas.find((l: any) => l.cotacao_id === c.cotacao_id)?.fornecedor}</option>)}</select></td>}
          </tr>)}</tbody>
        </table></div>
        {mapa.status === 'ADJUDICADA' ? <div className="aviso">Adjudicada: {mapa.justificativa_escolha}</div> : pode('CMP_RFQ', 'adjudicar') && <>
          <h2>Escolha</h2>
          <div className="form">
            <label className="span1">Modo<select value={escolha.modo} onChange={e => setEscolha({ ...escolha, modo: e.target.value })}><option value="unica">Proposta única</option><option value="item">Por item (divide em OCs)</option></select></label>
            {escolha.modo === 'unica' && <label className="span3">Proposta selecionada<Selecao itens={mapa.propostas.map((l: any) => ({ id: l.cotacao_id, nome: `${l.fornecedor} · ${brl(l.preco_liquido_comparado)}` }))} value={escolha.cotacao_id} rotulo={x => x.nome} onChange={v => setEscolha({ ...escolha, cotacao_id: v })} /></label>}
            <label className="span4">Justificativa da escolha *<textarea rows={2} value={escolha.justificativa} onChange={e => setEscolha({ ...escolha, justificativa: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={async () => (await confirmar('Adjudicar a RFQ?')) && adjudicar()}>Adjudicar</button></div>
        </>}
      </>}
      {tec && <Modal titulo={`Avaliação técnica — ${tec.fornecedor}`} onFechar={() => setTec(null)}>
        <div className="form">
          <label>Resultado<select value={tec.resultado} onChange={e => setTec({ ...tec, resultado: e.target.value })}><option value="CONFORME">Conforme</option><option value="NAO_CONFORME">Não conforme</option></select></label>
          <label className="span4">Parecer (15+ caracteres)<textarea rows={3} value={tec.parecer} onChange={e => setTec({ ...tec, parecer: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/compras/rfqs/${rfqId}/propostas/${tec.cotacao_id}/avaliacao-tecnica`, { body: { resultado: tec.resultado, parecer: tec.parecer } }), setErro, () => { setTec(null); carregar() })}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ---- Negociação e rodadas (ERP-0043) -------------------------------------------------------

export function Negociacao() {
  const { pode } = useAuth()
  const { rfqs, carregar: recarregar } = useRfqs('ENVIADA,EM_NEGOCIACAO,ADJUDICADA')
  const [rfqId, setRfqId] = useState('')
  const [dados, setDados] = useState<any | null>(null)
  const [rodada, setRodada] = useState<any | null>(null)
  const [contra, setContra] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { if (rfqId) api(`/compras/rfqs/${rfqId}/negociacoes`).then(setDados).catch(e => setErro(e.message)) }, [rfqId])
  useEffect(carregar, [carregar])
  const rfq = dados?.rfq
  const respondidas = dados ? dados.historico.filter((c: any) => c.situacao === 'VALIDA' && c.rodada === rfq.rodada_atual) : []
  const naRodada = rfq ? rfq.convidados.filter((c: any) => c.rodada === rfq.rodada_atual && c.status_resposta === 'CONVIDADO') : []
  return (
    <>
      <div className="topo"><h1>Negociação e rodadas</h1>
        {rfq && ['ENVIADA', 'EM_NEGOCIACAO'].includes(rfq.status) && pode('CMP_RFQ', 'negociar') && <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setRodada({ fornecedores: respondidas.map((c: any) => c.fornecedor_id), prazo_resposta: hoje(3) })}>Nova rodada</button>
          {rfq.status === 'EM_NEGOCIACAO' && naRodada.length > 0 && <button className="primario" onClick={() => setContra({ fornecedor_id: '', novo_prazo_dias: 7, valor_frete: '', validade: '', concessoes: '', acordo_comercial: '', observacao: '', data_negociacao: hoje(), precos: Object.fromEntries(rfq.itens.map((i: any) => [i.id, ''])) })}>Registrar contraproposta</button>}
        </div>}</div>
      <div className="filtros"><label>RFQ<Selecao itens={rfqs} value={rfqId} vazio="Selecione" rotulo={r => `${r.numero} · ${r.requisicao_titulo} (${r.status})`} onChange={setRfqId} /></label></div>
      {erro && !rodada && !contra && <div className="erro">{erro}</div>}
      {dados && <>
        <p className="muted">Rodada {rfq.rodada_atual} de {rfq.max_rodadas} · resposta até {dataBR(rfq.prazo_resposta)}. A contraproposta substitui a anterior e não pode piorar o preço.</p>
        <div className="tabela"><table>
          <thead><tr><th>Fornecedor</th><th>Rodada</th><th className="num">Preço inicial</th><th className="num">Anterior</th><th className="num">Atual</th><th className="num">Redução</th><th className="num">Novo prazo</th><th>Concessões</th><th>Acordo</th><th>Data</th><th>Observação</th></tr></thead>
          <tbody>{dados.negociacoes.map((x: any) => <tr key={x.id}><td>{x.fornecedor}</td><td>{x.rodada}</td><td className="num">{brl(x.preco_inicial)}</td><td className="num">{brl(x.preco_anterior)}</td><td className="num">{brl(x.preco_atual)}</td>
            <td className="num">{brl(x.reducao)}</td><td className="num">{x.novo_prazo_dias}d</td><td>{x.concessoes}</td><td>{x.acordo_comercial}</td><td>{dataBR(x.data_negociacao)}</td><td>{x.observacao}</td></tr>)}</tbody>
        </table>{dados.negociacoes.length === 0 && <div className="vazio">Sem contrapropostas.</div>}</div>
        <h2>Histórico de propostas</h2>
        <div className="tabela"><table><thead><tr><th>Rodada</th><th>Fornecedor</th><th className="num">Total c/ IPI</th><th className="num">Prazo</th><th>Observação</th><th>Situação</th></tr></thead>
          <tbody>{dados.historico.map((c: any) => <tr key={c.id}><td>{c.rodada}</td><td>{c.fornecedor}</td><td className="num">{brl(c.total_com_ipi)}</td><td className="num">{c.prazo_entrega_dias}d</td><td>{c.observacao}</td><td><Situacao s={c.situacao} /></td></tr>)}</tbody></table></div>
      </>}
      {rodada && <Modal estreito titulo={`Rodada ${rfq.rodada_atual + 1}`} onFechar={() => setRodada(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form"><label className="span4">Prazo de resposta<input type="date" value={rodada.prazo_resposta} onChange={e => setRodada({ ...rodada, prazo_resposta: e.target.value })} /></label></div>
        {respondidas.map((c: any) => <label key={c.id} className="check"><input type="checkbox" checked={rodada.fornecedores.includes(c.fornecedor_id)} onChange={e => setRodada({ ...rodada, fornecedores: e.target.checked ? [...rodada.fornecedores, c.fornecedor_id] : rodada.fornecedores.filter((x: number) => x !== c.fornecedor_id) })} /> {c.fornecedor} · {brl(c.total_com_ipi)}</label>)}
        <div className="botoes"><button onClick={() => setRodada(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/compras/rfqs/${rfqId}/rodadas`, { body: rodada }), setErro, () => { setRodada(null); carregar(); recarregar() })}>Abrir rodada</button></div>
      </Modal>}
      {contra && <Modal titulo="Contraproposta" onFechar={() => setContra(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Fornecedor *<Selecao itens={naRodada.map((c: any) => ({ id: c.fornecedor_id, nome: c.fornecedor }))} value={contra.fornecedor_id} rotulo={x => x.nome} onChange={v => setContra({ ...contra, fornecedor_id: v })} /></label>
          <label className="span1">Novo prazo (dias) *<input type="number" min={0} value={contra.novo_prazo_dias} onChange={e => setContra({ ...contra, novo_prazo_dias: e.target.value })} /></label>
          <label className="span1">Data da negociação<input type="date" value={contra.data_negociacao} onChange={e => setContra({ ...contra, data_negociacao: e.target.value })} /></label>
          <label className="span1">Frete (vazio = mantém)<input type="number" min={0} step="0.01" value={contra.valor_frete} onChange={e => setContra({ ...contra, valor_frete: e.target.value })} /></label>
          <label className="span1">Nova validade<input type="date" value={contra.validade} onChange={e => setContra({ ...contra, validade: e.target.value })} /></label>
          <label className="span2">Concessões<input maxLength={255} value={contra.concessoes} onChange={e => setContra({ ...contra, concessoes: e.target.value })} /></label>
          <label className="span4">Acordo comercial<input maxLength={255} value={contra.acordo_comercial} onChange={e => setContra({ ...contra, acordo_comercial: e.target.value })} /></label>
          <label className="span4">Observação *<textarea rows={2} value={contra.observacao} onChange={e => setContra({ ...contra, observacao: e.target.value })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd.</th><th className="num">Novo preço *</th></tr></thead>
          <tbody>{rfq.itens.map((i: any) => <tr key={i.id}><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num"><input type="number" min={0} step="0.0001" value={contra.precos[i.id]} onChange={e => setContra({ ...contra, precos: { ...contra.precos, [i.id]: e.target.value } })} style={{ width: 110, textAlign: 'right' }} /></td></tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setContra(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/compras/rfqs/${rfqId}/contrapropostas`, { body: {
          fornecedor_id: Number(contra.fornecedor_id), novo_prazo_dias: Number(contra.novo_prazo_dias), valor_frete: n(contra.valor_frete), validade: contra.validade || null,
          concessoes: contra.concessoes || null, acordo_comercial: contra.acordo_comercial || null, observacao: contra.observacao, data_negociacao: contra.data_negociacao || null,
          itens: Object.entries(contra.precos).map(([k, v]) => ({ requisicao_item_id: Number(k), preco_unitario: Number(v || 0) })) } }), setErro, () => { setContra(null); carregar() })}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ---- Contratos de fornecimento e catálogo (ERP-0047) ---------------------------------------

export function ContratosFornecimento() {
  const { pode } = useAuth()
  const { fornecedores, condicoes, produtos, categorias, locais, naturezas } = useCadastrosCompras()
  const [lista, setLista] = useState<any[]>([])
  const [catalogo, setCatalogo] = useState<any[]>([])
  const [ver, setVer] = useState<'contratos' | 'catalogo'>('contratos')
  const [form, setForm] = useState<any | null>(null)
  const [sel, setSel] = useState<any | null>(null)
  const [lib, setLib] = useState<any | null>(null)
  const [reqs, setReqs] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/compras/contratos').then(l => { setLista(l); setSel((s: any) => l.find(c => c.id === s?.id) ?? null) }).catch(e => setErro(e.message))
    api<any[]>('/compras/catalogo').then(setCatalogo).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const novo = () => setForm({ fornecedor_id: '', categoria_id: '', objeto: '', vigencia_inicio: hoje(), vigencia_fim: hoje(365), indice_reajuste: 'IPCA', data_reajuste: '', tolerancia_consumo: 0, condicao_pagamento_id: '', prazo_entrega_dias: 5, itens: [{ produto_id: '', descricao: '', unidade: 'UN', quantidade_contratada: '', preco_negociado: '', aliquota_ipi: 0 }] })
  const salvar = () => {
    const corpo = { ...form, fornecedor_id: Number(form.fornecedor_id), categoria_id: n(form.categoria_id), condicao_pagamento_id: n(form.condicao_pagamento_id), data_reajuste: form.data_reajuste || null,
      indice_reajuste: form.indice_reajuste || null, tolerancia_consumo: Number(form.tolerancia_consumo), prazo_entrega_dias: Number(form.prazo_entrega_dias),
      itens: form.itens.map((i: any) => ({ produto_id: n(i.produto_id), descricao: i.descricao, unidade: i.unidade, quantidade_contratada: Number(i.quantidade_contratada), preco_negociado: Number(i.preco_negociado), aliquota_ipi: Number(i.aliquota_ipi || 0) })) }
    delete corpo.id
    tentar(() => form.id ? api(`/compras/contratos/${form.id}`, { method: 'PUT', body: corpo }) : api('/compras/contratos', { body: corpo }), setErro, () => { setForm(null); carregar() })
  }
  const acao = (caminho: string, corpo?: any) => tentar(() => api(`/compras/contratos/${sel.id}/${caminho}`, { body: corpo ?? {} }), setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Compras por contrato</h1>{pode('CMP_CONTRATOS', 'incluir') && <button className="primario" onClick={novo}>Novo contrato</button>}</div>
      <Abas ativa={ver} onTrocar={a => setVer(a as any)} abas={[['contratos', 'Contratos'], ['catalogo', 'Catálogo corporativo']]} />
      {erro && !form && !lib && <div className="erro">{erro}</div>}
      {ver === 'catalogo' && <div className="tabela"><table>
        <thead><tr><th>Contrato</th><th>Fornecedor</th><th>Item</th><th>Un.</th><th className="num">Preço</th><th className="num">IPI %</th><th className="num">Saldo</th><th>Vigência</th><th className="num">Entrega</th></tr></thead>
        <tbody>{catalogo.map((c, i) => <tr key={i}><td>{c.contrato}</td><td>{c.fornecedor}</td><td>{c.descricao}</td><td>{c.unidade}</td><td className="num">{brl(c.preco)}</td><td className="num">{num(c.aliquota_ipi)}</td><td className="num">{num(c.saldo, 2)}</td><td>{dataBR(c.vigencia_fim)}</td><td className="num">{c.prazo_entrega_dias}d</td></tr>)}</tbody>
      </table>{catalogo.length === 0 && <div className="vazio">Nenhum contrato vigente.</div>}</div>}
      {ver === 'contratos' && <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Fornecedor</th><th>Objeto</th><th>Vigência</th><th>Reajuste</th><th className="num">Contratado</th><th className="num">Consumido</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => setSel(c)}><td>{c.numero}</td><td>{c.fornecedor}</td><td>{c.objeto}</td>
          <td>{dataBR(c.vigencia_inicio)} a {dataBR(c.vigencia_fim)}</td><td>{c.indice_reajuste}</td><td className="num">{brl(c.valor_contratado)}</td><td className="num">{brl(c.valor_consumido)}</td><td><Situacao s={c.status} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum contrato.</div>}</div>}
      {ver === 'contratos' && sel && <>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('CMP_CONTRATOS', 'alterar') && <button onClick={() => setForm({ ...sel, categoria_id: sel.categoria_id ?? '', condicao_pagamento_id: sel.condicao_pagamento_id ?? '', data_reajuste: sel.data_reajuste ?? '', indice_reajuste: sel.indice_reajuste ?? '', itens: sel.itens.map((i: any) => ({ ...i, produto_id: i.produto_id ?? '' })) })}>Editar</button>}
          {['RASCUNHO', 'SUSPENSO'].includes(sel.status) && pode('CMP_CONTRATOS', 'ativar') && <button className="primario" onClick={async () => (await confirmar('Ativar o contrato?')) && acao('ativar')}>Ativar</button>}
          {sel.status === 'VIGENTE' && pode('CMP_CONTRATOS', 'liberar') && <button className="primario" onClick={() => { api<any[]>('/compras/requisicoes?status=APROVADA').then(setReqs).catch(() => undefined); setLib({ requisicao_id: '', data: hoje(), natureza_id: '', local_id: '' }) }}>Liberar (requisição)</button>}
          {sel.status === 'VIGENTE' && pode('CMP_CONTRATOS', 'reajustar') && <button onClick={async () => { const p = await pedirTexto('Percentual de reajuste (%):'); const m = p && (await pedirTexto('Motivo do reajuste:')); if (p && m) acao('reajustar', { percentual: Number(p), motivo: m }) }}>Reajustar</button>}
          {['VIGENTE', 'SUSPENSO'].includes(sel.status) && pode('CMP_CONTRATOS', 'encerrar') && <>
            {sel.status === 'VIGENTE' && <button onClick={async () => { const m = await pedirTexto('Motivo da suspensão:'); if (m) acao('situacao', { situacao: 'SUSPENSO', motivo: m }) }}>Suspender</button>}
            <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do encerramento:'); if (m) acao('situacao', { situacao: 'ENCERRADO', motivo: m }) }}>Encerrar</button></>}
        </div>
        <h2>Itens · tolerância de consumo {num(sel.tolerancia_consumo)}%</h2>
        <div className="tabela"><table><thead><tr><th>Item</th><th>Un.</th><th className="num">Contratado</th><th className="num">Consumido</th><th className="num">Saldo</th><th className="num">Preço negociado</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.descricao}</td><td>{i.unidade}</td><td className="num">{num(i.quantidade_contratada, 2)}</td><td className="num">{num(i.quantidade_consumida, 2)}</td><td className="num">{num(i.saldo, 2)}</td><td className="num">{brl(i.preco_negociado)}</td></tr>)}</tbody></table></div>
        <h2>Liberações</h2>
        <div className="tabela"><table><thead><tr><th>Número</th><th>Requisição</th><th>OC</th><th>Data</th><th className="num">Quantidade</th><th className="num">Valor</th></tr></thead>
          <tbody>{sel.liberacoes.map((l: any) => <tr key={l.id}><td>{l.numero}</td><td>{l.requisicao_id}</td><td>{l.ordem_id}</td><td>{dataBR(l.data)}</td><td className="num">{num(l.quantidade, 2)}</td><td className="num">{brl(l.valor)}</td></tr>)}</tbody></table></div>
        {sel.reajustes.length > 0 && <><h2>Reajustes</h2><div className="tabela"><table><thead><tr><th>Data</th><th className="num">%</th><th>Motivo</th></tr></thead>
          <tbody>{sel.reajustes.map((r: any) => <tr key={r.id}><td>{dataBR(r.data)}</td><td className="num">{num(r.percentual, 4)}</td><td>{r.motivo}</td></tr>)}</tbody></table></div></>}
      </>}
      {form && <Modal largo titulo={form.id ? `Contrato ${form.numero}` : 'Novo contrato'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Fornecedor *<Selecao required itens={fornecedores} value={form.fornecedor_id} rotulo={f => f.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label className="span2">Categoria<Selecao itens={categorias} value={form.categoria_id} rotulo={c => c.nome} onChange={v => setForm({ ...form, categoria_id: v })} /></label>
          <label className="span4">Objeto *<input maxLength={200} value={form.objeto} onChange={e => setForm({ ...form, objeto: e.target.value })} /></label>
          <label className="span1">Vigência inicial *<input type="date" value={form.vigencia_inicio} onChange={e => setForm({ ...form, vigencia_inicio: e.target.value })} /></label>
          <label className="span1">Vigência final *<input type="date" value={form.vigencia_fim} onChange={e => setForm({ ...form, vigencia_fim: e.target.value })} /></label>
          <label className="span1">Índice de reajuste<select value={form.indice_reajuste} onChange={e => setForm({ ...form, indice_reajuste: e.target.value })}><option value="">Sem reajuste</option>{['IPCA', 'IGPM', 'INPC', 'FIXO'].map(i => <option key={i}>{i}</option>)}</select></label>
          <label className="span1">Data do reajuste<input type="date" value={form.data_reajuste} onChange={e => setForm({ ...form, data_reajuste: e.target.value })} /></label>
          <label className="span1">Tolerância de consumo (%)<input type="number" min={0} step="0.01" value={form.tolerancia_consumo} onChange={e => setForm({ ...form, tolerancia_consumo: e.target.value })} /></label>
          <label className="span2">Condição de pagamento<Selecao itens={condicoes} value={form.condicao_pagamento_id} rotulo={c => `${c.codigo} ${c.descricao}`} onChange={v => setForm({ ...form, condicao_pagamento_id: v })} /></label>
          <label className="span1">Prazo de entrega (dias)<input type="number" min={0} value={form.prazo_entrega_dias} onChange={e => setForm({ ...form, prazo_entrega_dias: e.target.value })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th>Produto</th><th>Descrição *</th><th>Un.</th><th className="num">Qtd. contratada *</th><th className="num">Preço negociado *</th><th className="num">IPI %</th><th /></tr></thead>
          <tbody>{form.itens.map((i: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}><td><Selecao itens={produtos} value={i.produto_id} rotulo={p => `${p.codigo} ${p.descricao}`} onChange={v => { const p = produtos.find(x => String(x.id) === v); setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === k ? { ...x, produto_id: v, descricao: x.descricao || p?.descricao || '', unidade: p?.unidade || x.unidade } : x) }) }} /></td>
              <td><input value={i.descricao} onChange={e => set('descricao', e.target.value)} /></td><td><input style={{ width: 56 }} value={i.unidade} onChange={e => set('unidade', e.target.value)} /></td>
              {['quantidade_contratada', 'preco_negociado', 'aliquota_ipi'].map(c => <td key={c} className="num"><input type="number" min={0} step="0.0001" style={{ width: 100, textAlign: 'right' }} value={i[c]} onChange={e => set(c, e.target.value)} /></td>)}
              <td>{form.itens.length > 1 && <button className="pequeno perigo" onClick={() => setForm({ ...form, itens: form.itens.filter((_: any, j: number) => j !== k) })}>×</button>}</td></tr> })}</tbody></table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, itens: [...form.itens, { produto_id: '', descricao: '', unidade: 'UN', quantidade_contratada: '', preco_negociado: '', aliquota_ipi: 0 }] })}>+ Item</button>
          <button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
      {lib && <Modal estreito titulo={`Liberação do contrato ${sel.numero}`} onFechar={() => setLib(null)}>
        {erro && <div className="erro">{erro}</div>}
        <p className="muted">A requisição aprovada é atendida com os preços do contrato: gera a OC sem nova cotação, dentro do saldo e da tolerância.</p>
        <div className="form">
          <label className="span4">Requisição de liberação *<Selecao itens={reqs} value={lib.requisicao_id} rotulo={r => `${r.numero} · ${r.titulo}`} onChange={v => setLib({ ...lib, requisicao_id: v })} /></label>
          <label className="span2">Data<input type="date" value={lib.data} onChange={e => setLib({ ...lib, data: e.target.value })} /></label>
          <label className="span2">Almoxarifado<Selecao itens={locais} value={lib.local_id} rotulo={l => `${l.codigo} ${l.descricao}`} onChange={v => setLib({ ...lib, local_id: v })} /></label>
          <label className="span4">Natureza<Selecao itens={naturezas} value={lib.natureza_id} rotulo={x => `${x.codigo} ${x.descricao}`} onChange={v => setLib({ ...lib, natureza_id: v })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setLib(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/compras/contratos/${sel.id}/liberar`, { body: { requisicao_id: Number(lib.requisicao_id), data: lib.data || null, natureza_id: n(lib.natureza_id), local_id: n(lib.local_id) } }), setErro, () => { setLib(null); carregar() })}>Liberar</button></div>
      </Modal>}
    </>
  )
}

// ---- Compras emergenciais (ERP-0048) ---------------------------------------------------------

export function ComprasEmergenciais() {
  const { pode, me } = useAuth() as any
  const { fornecedores, condicoes, produtos, locais, naturezas, nomeUsuario } = useCadastrosCompras()
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [emitir, setEmitir] = useState<any | null>(null)
  const [aba, setAba] = useState('id')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/emergenciais').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const novo = () => { setAba('id'); setForm({ titulo: '', justificativa: '', urgencia_maxima: false, risco_interrupcao: '', fornecedor_id: '', fornecedor_excepcional: false, cotacao_dispensada: true, motivo_dispensa: '', prazo_resposta_horas: 4, condicao_pagamento_id: '', itens: [{ produto_id: '', descricao: '', unidade: 'UN', quantidade: '', valor_estimado: '' }], evidencias: [] }) }
  const editar = (e: any) => { setAba('id'); setForm({ id: e.id, titulo: e.requisicao.titulo, justificativa: e.justificativa, urgencia_maxima: e.urgencia_maxima, risco_interrupcao: e.risco_interrupcao, fornecedor_id: e.fornecedor_id, fornecedor_excepcional: e.fornecedor_excepcional, cotacao_dispensada: e.cotacao_dispensada, motivo_dispensa: e.motivo_dispensa ?? '', prazo_resposta_horas: e.prazo_resposta_horas, condicao_pagamento_id: e.condicao_pagamento_id ?? '', itens: e.requisicao.itens.map((i: any) => ({ ...i, produto_id: i.produto_id ?? '' })), evidencias: e.evidencias }) }
  const salvar = () => {
    const corpo = { justificativa: form.justificativa, urgencia_maxima: form.urgencia_maxima, risco_interrupcao: form.risco_interrupcao, fornecedor_id: Number(form.fornecedor_id),
      fornecedor_excepcional: form.fornecedor_excepcional, cotacao_dispensada: form.cotacao_dispensada, motivo_dispensa: form.motivo_dispensa || null, prazo_resposta_horas: Number(form.prazo_resposta_horas),
      condicao_pagamento_id: n(form.condicao_pagamento_id), evidencias: form.evidencias.map((e: any) => ({ documento: e.documento, motivo: e.motivo, responsavel: e.responsavel })),
      requisicao: { titulo: form.titulo, itens: form.itens.map((i: any) => ({ produto_id: n(i.produto_id), descricao: i.descricao, unidade: i.unidade, quantidade: Number(i.quantidade), valor_estimado: Number(i.valor_estimado || 0) })) } }
    tentar(() => form.id ? api(`/compras/emergenciais/${form.id}`, { method: 'PUT', body: corpo }) : api('/compras/emergenciais', { body: corpo }), setErro, () => { setForm(null); carregar() })
  }
  const decidir = async (e: any, aprovar: boolean) => { const parecer = await pedirTexto(aprovar ? 'Parecer da aprovação extraordinária:' : 'Motivo da reprovação:'); if (parecer !== null) tentar(() => api(`/compras/emergenciais/${e.id}/decidir`, { body: { aprovar, parecer } }), setErro, carregar) }
  return (
    <>
      <div className="topo"><h1>Compras emergenciais</h1>{pode('CMP_EMERGENCIAIS', 'incluir') && <button className="primario" onClick={novo}>Nova compra emergencial</button>}</div>
      <p className="muted">Fora das alçadas comuns: justificativa, evidências e aprovação extraordinária por quem não solicitou. Fornecedor bloqueado continua bloqueado; o título sai da nota conferida.</p>
      {erro && !form && !emitir && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Req.</th><th>Título</th><th>Fornecedor</th><th>Urgência</th><th>Cotação</th><th>Solicitante</th><th>Aprovador</th><th className="num">Evidências</th><th>Situação</th><th /></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={e.prazo_estourado ? 'alerta' : ''}><td>{e.requisicao.numero}</td><td>{e.requisicao.titulo}</td><td>{e.fornecedor}{e.fornecedor_excepcional && ' (excepcional)'}</td>
          <td>{e.urgencia_maxima ? 'Máxima' : 'Alta'} · {e.prazo_resposta_horas}h</td><td>{e.cotacao_dispensada ? 'Dispensada' : 'Proposta única'}</td><td>{nomeUsuario(e.solicitante_id)}</td><td>{nomeUsuario(e.aprovador_id)}</td>
          <td className="num">{e.evidencias.length}</td><td><Situacao s={e.status} /></td>
          <td className="acoes">
            {e.status === 'SOLICITADA' && pode('CMP_EMERGENCIAIS', 'alterar') && <button className="pequeno" onClick={() => editar(e)}>Editar</button>}
            {e.status === 'SOLICITADA' && pode('CMP_EMERGENCIAIS', 'aprovar') && me?.id !== e.solicitante_id && <><button className="pequeno primario" onClick={() => decidir(e, true)}>Aprovar</button><button className="pequeno perigo" onClick={() => decidir(e, false)}>Reprovar</button></>}
            {e.status === 'APROVADA' && pode('CMP_EMERGENCIAIS', 'emitir') && <button className="pequeno primario" onClick={() => setEmitir({ e, local_id: '', natureza_id: '', valor_frete: 0, prazo_entrega_dias: 1, precos: Object.fromEntries(e.requisicao.itens.map((i: any) => [i.id, i.valor_estimado])) })}>Emitir OC</button>}
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma compra emergencial.</div>}</div>
      {form && <Modal largo titulo={form.id ? 'Compra emergencial' : 'Nova compra emergencial'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas ativa={aba} onTrocar={setAba} abas={[['id', 'Identificação'], ['itens', 'Itens'], ['evid', 'Evidências']]} />
        {aba === 'id' && <div className="form">
          <label className="span4">Título *<input maxLength={150} value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
          <label className="span4">Justificativa emergencial * (mín. 30 caracteres)<textarea rows={3} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
          <label className="span2">Risco de interrupção *<input maxLength={255} value={form.risco_interrupcao} onChange={e => setForm({ ...form, risco_interrupcao: e.target.value })} /></label>
          <label className="span1">Prazo de resposta (h)<input type="number" min={1} value={form.prazo_resposta_horas} onChange={e => setForm({ ...form, prazo_resposta_horas: e.target.value })} /></label>
          <label className="check span1"><input type="checkbox" checked={form.urgencia_maxima} onChange={e => setForm({ ...form, urgencia_maxima: e.target.checked })} /> Urgência máxima</label>
          <label className="span2">Fornecedor *<Selecao itens={fornecedores} value={form.fornecedor_id} rotulo={f => f.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label className="check span2"><input type="checkbox" checked={form.fornecedor_excepcional} onChange={e => setForm({ ...form, fornecedor_excepcional: e.target.checked })} /> Fornecedor excepcional</label>
          <label className="span2">Condição de pagamento<Selecao itens={condicoes} value={form.condicao_pagamento_id} rotulo={c => `${c.codigo} ${c.descricao}`} onChange={v => setForm({ ...form, condicao_pagamento_id: v })} /></label>
          <label className="check span2"><input type="checkbox" checked={form.cotacao_dispensada} onChange={e => setForm({ ...form, cotacao_dispensada: e.target.checked })} /> Cotação dispensada</label>
          {form.cotacao_dispensada && <label className="span4">Motivo da dispensa *<input maxLength={255} value={form.motivo_dispensa} onChange={e => setForm({ ...form, motivo_dispensa: e.target.value })} /></label>}
        </div>}
        {aba === 'itens' && <div className="tabela"><table><thead><tr><th>Produto</th><th>Descrição *</th><th>Un.</th><th className="num">Qtd. *</th><th className="num">Vlr. estimado</th><th /></tr></thead>
          <tbody>{form.itens.map((i: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}><td><Selecao itens={produtos} value={i.produto_id} rotulo={p => `${p.codigo} ${p.descricao}`} onChange={v => set('produto_id', v)} /></td><td><input value={i.descricao} onChange={e => set('descricao', e.target.value)} /></td>
              <td><input style={{ width: 56 }} value={i.unidade} onChange={e => set('unidade', e.target.value)} /></td><td className="num"><input type="number" min={0} value={i.quantidade} onChange={e => set('quantidade', e.target.value)} style={{ width: 90 }} /></td>
              <td className="num"><input type="number" min={0} step="0.01" value={i.valor_estimado} onChange={e => set('valor_estimado', e.target.value)} style={{ width: 100 }} /></td>
              <td>{form.itens.length > 1 && <button className="pequeno perigo" onClick={() => setForm({ ...form, itens: form.itens.filter((_: any, j: number) => j !== k) })}>×</button>}</td></tr> })}</tbody></table>
          <button onClick={() => setForm({ ...form, itens: [...form.itens, { produto_id: '', descricao: '', unidade: 'UN', quantidade: '', valor_estimado: '' }] })}>+ Item</button></div>}
        {aba === 'evid' && <div className="tabela"><table><thead><tr><th>Documento</th><th>Motivo</th><th>Responsável</th><th /></tr></thead>
          <tbody>{form.evidencias.map((ev: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, evidencias: form.evidencias.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}>{['documento', 'motivo', 'responsavel'].map(c => <td key={c}><input value={ev[c]} onChange={e => set(c, e.target.value)} /></td>)}<td><button className="pequeno perigo" onClick={() => setForm({ ...form, evidencias: form.evidencias.filter((_: any, j: number) => j !== k) })}>×</button></td></tr> })}</tbody></table>
          <button onClick={() => setForm({ ...form, evidencias: [...form.evidencias, { documento: '', motivo: '', responsavel: '' }] })}>+ Evidência</button></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
      {emitir && <Modal titulo={`Emitir OC emergencial — requisição ${emitir.e.requisicao.numero}`} onFechar={() => setEmitir(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Almoxarifado<Selecao itens={locais} value={emitir.local_id} rotulo={l => `${l.codigo} ${l.descricao}`} onChange={v => setEmitir({ ...emitir, local_id: v })} /></label>
          <label className="span2">Natureza<Selecao itens={naturezas} value={emitir.natureza_id} rotulo={x => `${x.codigo} ${x.descricao}`} onChange={v => setEmitir({ ...emitir, natureza_id: v })} /></label>
          <label className="span1">Frete<input type="number" min={0} step="0.01" value={emitir.valor_frete} onChange={e => setEmitir({ ...emitir, valor_frete: e.target.value })} /></label>
          <label className="span1">Prazo (dias)<input type="number" min={0} value={emitir.prazo_entrega_dias} onChange={e => setEmitir({ ...emitir, prazo_entrega_dias: e.target.value })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd.</th><th className="num">Preço *</th></tr></thead>
          <tbody>{emitir.e.requisicao.itens.map((i: any) => <tr key={i.id}><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num"><input type="number" min={0} step="0.0001" value={emitir.precos[i.id]} onChange={e => setEmitir({ ...emitir, precos: { ...emitir.precos, [i.id]: e.target.value } })} /></td></tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setEmitir(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/compras/emergenciais/${emitir.e.id}/emitir`, { body: {
          local_id: n(emitir.local_id), natureza_id: n(emitir.natureza_id), valor_frete: Number(emitir.valor_frete || 0), prazo_entrega_dias: Number(emitir.prazo_entrega_dias || 0),
          itens: Object.entries(emitir.precos).map(([k, v]) => ({ requisicao_item_id: Number(k), preco_unitario: Number(v || 0) })) } }), setErro, () => { setEmitir(null); carregar() })}>Emitir OC</button></div>
      </Modal>}
    </>
  )
}
