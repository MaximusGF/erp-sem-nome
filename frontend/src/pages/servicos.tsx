// Serviços e assistência técnica (Atlas ERP-0279 a ERP-0290)
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import Modal from '../components/Modal'
import { ProcedimentoVigente } from '../components/ProcedimentoVigente'
import { confirmar as confirmarDialogo, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'
import { AssistenteChamado, HistoricoItem, PainelOs } from './servicos_v10' // claude-2 — V10 pacote C2

const B = '/servicos'
async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const confirmar = async (texto: string) => await confirmarDialogo(texto)
const dataHora = (s?: string | null) => (s ? `${dataBR(s)} ${s.slice(11, 16)}` : '—')
const VERDE = ['ACEITA', 'FATURADA', 'ENCERRADA', 'EMITIDO', 'APROVADO', 'RESOLVIDO', 'ENCERRADO', 'VIGENTE', 'CONCLUIDA', 'COBERTA', 'REALIZADA', 'OK']
const VERMELHO = ['CANCELADO', 'CANCELADA', 'REPROVADO', 'REJEITADO', 'EXPIRADA', 'NAO_COBERTA', 'NOK']
const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${VERDE.includes(s) ? 'FATURADO' : VERMELHO.includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
// prioridade com a cor semântica da paleta (crítica = perigo, alta = atenção, média = informação, baixa = neutra)
const Prioridade = ({ p }: { p: string }) => <span className={`prioridade ${p}`}>{rotuloCodigo(p)}</span>
const PRIORIDADES = ['CRITICA', 'ALTA', 'MEDIA', 'BAIXA']
const CATEGORIAS = ['INSTALACAO', 'MONTAGEM', 'MANUTENCAO_PREVENTIVA', 'MANUTENCAO_CORRETIVA', 'VISTORIA', 'CONSULTORIA']
const CANAIS = ['TELEFONE', 'EMAIL', 'PORTAL', 'WHATSAPP', 'PRESENCIAL']
const nulo = (v: any) => (v === '' || v === undefined ? null : v)

function useAux(quais: string[]) {
  const [aux, setAux] = useState<Record<string, any[]>>({})
  useEffect(() => {
    const urls: Record<string, string> = {
      clientes: '/cadastros/parceiros', produtos: '/cadastros/produtos', servicos: `${B}/catalogo?ativo=true`,
      tecnicos: `${B}/tecnicos?ativo=true`, politicas: `${B}/sla/politicas`, checklists: `${B}/checklists`,
      condicoes: '/cadastros/condicoes-pagamento', naturezas: '/cadastros/naturezas?ativo=true',
    }
    quais.forEach(k => api<any[]>(urls[k]).then(v => setAux(a => ({ ...a, [k]: v }))).catch(() => undefined))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return (k: string) => aux[k] ?? []
}
const Sel = ({ itens, value, onChange, vazio, rotulo }: { itens: any[]; value: any; onChange: (v: number | null) => void; vazio: string; rotulo?: (i: any) => string }) => (
  <select value={value ?? ''} onChange={e => onChange(e.target.value ? Number(e.target.value) : null)}>
    <option value="">{vazio}</option>
    {itens.map(i => <option key={i.id} value={i.id}>{rotulo ? rotulo(i) : (i.codigo ? `${i.codigo} ${i.descricao ?? i.nome}` : i.nome ?? i.descricao)}</option>)}
  </select>
)
function Kpi({ rotulo, valor, alerta }: { rotulo: string; valor: any; alerta?: boolean }) {
  return <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{rotulo}</div><div className="valor">{valor}</div></div>
}

// ---- Catálogo de serviços e checklists (ERP-0279) ------------------------------------------------

export function CatalogoServicos() {
  const aux = useAux(['produtos', 'checklists'])
  const [lista, setLista] = useState<any[]>([])
  const [checklists, setChecklists] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ q: '', categoria: '' })
  const [form, setForm] = useState<any | null>(null)
  const [chk, setChk] = useState<any | null>(null)
  const [aba, setAba] = useState<'servicos' | 'checklists'>('servicos')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const p = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))
    api<any[]>(`${B}/catalogo?${p}`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/checklists`).then(setChecklists).catch(() => undefined)
  }, [filtro])
  useEffect(carregar, [carregar])
  const novo = () => setForm({ codigo: '', descricao: '', categoria: 'MANUTENCAO_CORRETIVA', prazo_padrao_horas: 1, garantia_dias: 90, preco_base: 0,
    unidade_cobranca: 'SERVICO', codigo_tributacao_nacional: '', codigo_nbs: '', aliquota_iss: 5, iss_retido: false, retem_inss: false, checklist_id: null, ativo: true, componentes: [] })
  const salvar = () => tentar(() => api(form.id ? `${B}/catalogo/${form.id}` : `${B}/catalogo`, {
    method: form.id ? 'PUT' : 'POST', body: { ...form, codigo_nbs: nulo(form.codigo_nbs), componentes: form.componentes.map((c: any) => ({ ...c, produto_id: nulo(c.produto_id), descricao: nulo(c.descricao) })) },
  }), setErro, () => { setForm(null); carregar() })
  const setComp = (i: number, k: string, v: any) => setForm({ ...form, componentes: form.componentes.map((c: any, j: number) => j === i ? { ...c, [k]: v } : c) })
  const custo = form ? form.componentes.reduce((s: number, c: any) => s + Number(c.quantidade || 0) * Number(c.custo_unitario || 0), 0) : 0
  return (
    <>
      <div className="topo"><h1>Catálogo de serviços</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          {aba === 'servicos' ? <button className="primario" onClick={novo}>Novo serviço</button>
            : <button className="primario" onClick={() => setChk({ descricao: '', categoria: '', ativo: true, itens: [{ criterio: '', tipo: 'OK_NOK', obrigatorio: true, exige_evidencia: false }] })}>Novo checklist</button>}
        </div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas">
        <button className={aba === 'servicos' ? 'ativa' : ''} onClick={() => setAba('servicos')}>Serviços</button>
        <button className={aba === 'checklists' ? 'ativa' : ''} onClick={() => setAba('checklists')}>Checklists configuráveis</button></div>
      {aba === 'servicos' && <>
        <div className="filtros">
          <input placeholder="Código ou descrição" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} />
          <select value={filtro.categoria} onChange={e => setFiltro({ ...filtro, categoria: e.target.value })}><option value="">Todas as categorias</option>{CATEGORIAS.map(c => <option key={c}>{c}</option>)}</select>
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Código</th><th>Descrição</th><th>Categoria</th><th>Unidade</th><th className="num">Preço base</th><th className="num">Custo</th><th className="num">Margem</th><th>Garantia</th><th>cTribNac / ISS</th><th>Situação</th><th></th></tr></thead>
          <tbody>{lista.map(s => <tr key={s.id}>
            <td>{s.codigo}</td><td>{s.descricao}</td><td>{s.categoria}</td><td>{s.unidade_cobranca}</td><td className="num">{brl(s.preco_base)}</td>
            <td className="num">{brl(s.custo_componentes)}</td><td className="num">{s.margem_percentual == null ? '—' : `${num(s.margem_percentual, 1)}%`}</td>
            <td>{s.garantia_dias} dias</td><td>{s.codigo_tributacao_nacional} / {num(s.aliquota_iss)}%{s.iss_retido ? ' retido' : ''}</td>
            <td><Situacao s={s.ativo ? 'ATIVO' : 'CANCELADO'} /></td>
            <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...s, codigo_nbs: s.codigo_nbs ?? '', componentes: s.componentes.map((c: any) => ({ tipo: c.tipo, produto_id: c.produto_id, descricao: c.descricao, quantidade: c.quantidade, custo_unitario: c.custo_unitario, preco_unitario: c.preco_unitario })) })}>Editar</button>
              <button className="pequeno perigo" onClick={async () => (await confirmar(`Excluir ${s.codigo}?`)) && tentar(() => api(`${B}/catalogo/${s.id}`, { method: 'DELETE' }), setErro, carregar)}>Excluir</button></td>
          </tr>)}</tbody>
        </table>{lista.length === 0 && <div className="vazio">Nenhum serviço.</div>}</div>
      </>}
      {aba === 'checklists' && <div className="tabela"><table>
        <thead><tr><th>Descrição</th><th>Categoria</th><th>Critérios</th><th></th></tr></thead>
        <tbody>{checklists.map(c => <tr key={c.id}><td>{c.descricao}</td><td>{c.categoria ?? '—'}</td>
          <td>{c.itens.map((i: any) => `${i.criterio}${i.tipo === 'MEDICAO' ? ` (${i.minimo ?? '−∞'}–${i.maximo ?? '∞'} ${i.unidade ?? ''})` : ''}`).join('; ')}</td>
          <td><button className="pequeno" onClick={() => setChk({ ...c, categoria: c.categoria ?? '' })}>Editar</button></td></tr>)}</tbody>
      </table>{checklists.length === 0 && <div className="vazio">Nenhum checklist.</div>}</div>}

      {form && <Modal titulo={form.id ? `Serviço ${form.codigo}` : 'Novo serviço'} onFechar={() => setForm(null)} largo>
        <h3>Identificação e operação</h3>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Categoria<select value={form.categoria} onChange={e => setForm({ ...form, categoria: e.target.value })}>{CATEGORIAS.map(c => <option key={c}>{c}</option>)}</select></label>
          <label>Prazo padrão (h)<input type="number" value={form.prazo_padrao_horas} onChange={e => setForm({ ...form, prazo_padrao_horas: e.target.value })} /></label>
          <label>Garantia (dias)<input type="number" value={form.garantia_dias} onChange={e => setForm({ ...form, garantia_dias: Number(e.target.value) })} /></label>
          <label>Checklist<Sel itens={aux('checklists')} value={form.checklist_id} vazio="Sem checklist" onChange={v => setForm({ ...form, checklist_id: v })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativo</label>
        </div>
        <h3>Valores e cálculos · Financeiro · Fiscal</h3>
        <div className="form">
          <label>Preço base<input type="number" step="0.01" value={form.preco_base} onChange={e => setForm({ ...form, preco_base: e.target.value })} /></label>
          <label>Unidade de cobrança<select value={form.unidade_cobranca} onChange={e => setForm({ ...form, unidade_cobranca: e.target.value })}>{['HORA', 'SERVICO', 'VISITA', 'M2'].map(c => <option key={c}>{c}</option>)}</select></label>
          <label>cTribNac (LC 116)<input maxLength={6} value={form.codigo_tributacao_nacional} onChange={e => setForm({ ...form, codigo_tributacao_nacional: e.target.value })} /></label>
          <label>NBS<input maxLength={9} value={form.codigo_nbs} onChange={e => setForm({ ...form, codigo_nbs: e.target.value })} /></label>
          <label>Alíquota ISS (%)<input type="number" step="0.01" value={form.aliquota_iss} onChange={e => setForm({ ...form, aliquota_iss: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.iss_retido} onChange={e => setForm({ ...form, iss_retido: e.target.checked })} />ISS retido pelo tomador</label>
          <label className="check"><input type="checkbox" checked={form.retem_inss} onChange={e => setForm({ ...form, retem_inss: e.target.checked })} />Cessão de mão de obra (INSS 11%)</label>
          <label className="check"><input type="checkbox" checked={!!form.exige_previsita} onChange={e => setForm({ ...form, exige_previsita: e.target.checked })} />Exige pré-visita aprovada antes de agendar</label>
        </div>
        <h3>Componentes <span className="muted">custo {brl(custo)}</span></h3>
        <div className="tabela"><table>
          <thead><tr><th>Tipo</th><th>Material</th><th>Descrição</th><th className="num">Qtd / horas</th><th className="num">Custo</th><th className="num">Preço</th><th></th></tr></thead>
          <tbody>{form.componentes.map((c: any, i: number) => <tr key={i}>
            <td><select value={c.tipo} onChange={e => setComp(i, 'tipo', e.target.value)}><option>MATERIAL</option><option>MAO_OBRA</option></select></td>
            <td>{c.tipo === 'MATERIAL' && <Sel itens={aux('produtos')} value={c.produto_id} vazio="Produto…" onChange={v => setComp(i, 'produto_id', v)} />}</td>
            <td><input value={c.descricao ?? ''} onChange={e => setComp(i, 'descricao', e.target.value)} /></td>
            <td><input type="number" style={{ width: 80 }} value={c.quantidade} onChange={e => setComp(i, 'quantidade', e.target.value)} /></td>
            <td><input type="number" style={{ width: 90 }} value={c.custo_unitario} onChange={e => setComp(i, 'custo_unitario', e.target.value)} /></td>
            <td><input type="number" style={{ width: 90 }} value={c.preco_unitario} onChange={e => setComp(i, 'preco_unitario', e.target.value)} /></td>
            <td><button className="pequeno" onClick={() => setForm({ ...form, componentes: form.componentes.filter((_: any, j: number) => j !== i) })}>×</button></td>
          </tr>)}</tbody></table></div>
        <div className="botoes">
          <button onClick={() => setForm({ ...form, componentes: [...form.componentes, { tipo: 'MATERIAL', produto_id: null, descricao: '', quantidade: 1, custo_unitario: 0, preco_unitario: 0 }] })}>Adicionar componente</button>
          <button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}

      {chk && <Modal titulo={chk.id ? 'Checklist' : 'Novo checklist'} onFechar={() => setChk(null)} largo>
        <div className="form">
          <label className="span2">Descrição<input value={chk.descricao} onChange={e => setChk({ ...chk, descricao: e.target.value })} /></label>
          <label>Categoria<select value={chk.categoria} onChange={e => setChk({ ...chk, categoria: e.target.value })}><option value="">Qualquer</option>{CATEGORIAS.map(c => <option key={c}>{c}</option>)}</select></label>
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Critério</th><th>Tipo</th><th>Mín.</th><th>Máx.</th><th>Unid.</th><th>Obrig.</th><th>Evidência</th><th></th></tr></thead>
          <tbody>{chk.itens.map((it: any, i: number) => {
            const set = (k: string, v: any) => setChk({ ...chk, itens: chk.itens.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><input value={it.criterio} onChange={e => set('criterio', e.target.value)} /></td>
              <td><select value={it.tipo} onChange={e => set('tipo', e.target.value)}><option>OK_NOK</option><option>MEDICAO</option></select></td>
              <td><input type="number" style={{ width: 70 }} value={it.minimo ?? ''} onChange={e => set('minimo', nulo(e.target.value))} /></td>
              <td><input type="number" style={{ width: 70 }} value={it.maximo ?? ''} onChange={e => set('maximo', nulo(e.target.value))} /></td>
              <td><input style={{ width: 50 }} value={it.unidade ?? ''} onChange={e => set('unidade', nulo(e.target.value))} /></td>
              <td><input type="checkbox" checked={it.obrigatorio} onChange={e => set('obrigatorio', e.target.checked)} /></td>
              <td><input type="checkbox" checked={it.exige_evidencia} onChange={e => set('exige_evidencia', e.target.checked)} /></td>
              <td><button className="pequeno" onClick={() => setChk({ ...chk, itens: chk.itens.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody></table></div>
        <div className="botoes">
          <button onClick={() => setChk({ ...chk, itens: [...chk.itens, { criterio: '', tipo: 'OK_NOK', obrigatorio: true, exige_evidencia: false }] })}>Adicionar critério</button>
          <button className="primario" onClick={() => tentar(() => api(chk.id ? `${B}/checklists/${chk.id}` : `${B}/checklists`, { method: chk.id ? 'PUT' : 'POST', body: { ...chk, categoria: nulo(chk.categoria) } }), setErro, () => { setChk(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Chamados de assistência: fila em kanban com SLA (ERP-0280) -----------------------------------

function FormChamado({ inicial, onFechar, onSalvo }: { inicial: any; onFechar: () => void; onSalvo: () => void }) {
  const aux = useAux(['clientes', 'produtos', 'servicos', 'politicas'])
  const [f, setF] = useState<any>(inicial)
  const [erro, setErro] = useState('')
  const salvar = () => tentar(() => api(f.id ? `${B}/chamados/${f.id}` : `${B}/chamados`, {
    method: f.id ? 'PUT' : 'POST',
    body: { ...f, produto_id: nulo(f.produto_id), servico_id: nulo(f.servico_id), nf_origem_id: nulo(f.nf_origem_id), politica_id: nulo(f.politica_id), numero_serie: nulo(f.numero_serie), motivo_codigo: nulo(f.motivo_codigo), foto: nulo(f.foto), contato: nulo(f.contato), aberto_em: nulo(f.aberto_em) },
  }), setErro, onSalvo)
  return <Modal titulo={f.id ? `Chamado ${f.numero}` : 'Novo chamado'} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <h3>Identificação e operação</h3>
    <div className="form">
      <label className="span2">Cliente<Sel itens={aux('clientes')} value={f.cliente_id} vazio="Cliente…" rotulo={i => i.nome} onChange={v => setF({ ...f, cliente_id: v })} /></label>
      <label>Contato<input value={f.contato ?? ''} onChange={e => setF({ ...f, contato: e.target.value })} /></label>
      <label>Canal de entrada<select value={f.canal} onChange={e => setF({ ...f, canal: e.target.value })}>{CANAIS.map(c => <option key={c}>{c}</option>)}</select></label>
      <label>Produto<Sel itens={aux('produtos')} value={f.produto_id} vazio="—" onChange={v => setF({ ...f, produto_id: v })} /></label>
      <label>Serviço<Sel itens={aux('servicos')} value={f.servico_id} vazio="—" onChange={v => setF({ ...f, servico_id: v })} /></label>
      <label>Número de série<input value={f.numero_serie ?? ''} onChange={e => setF({ ...f, numero_serie: e.target.value })} /></label>
      <label>Prioridade<select value={f.prioridade} onChange={e => setF({ ...f, prioridade: e.target.value })}>{PRIORIDADES.map(p => <option key={p}>{p}</option>)}</select></label>
      <label className="span4">Assunto<input value={f.assunto} onChange={e => setF({ ...f, assunto: e.target.value })} /></label>
      <label className="span4">Descrição do problema<textarea value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} /></label>
      <label>Política de SLA<Sel itens={aux('politicas')} value={f.politica_id} vazio="Automática (cliente/padrão)" onChange={v => setF({ ...f, politica_id: v })} /></label>
      {!f.id && <label>Aberto em (retroativo)<input type="datetime-local" value={f.aberto_em ?? ''} onChange={e => setF({ ...f, aberto_em: e.target.value })} /></label>}
    </div>
    <AssistenteChamado f={f} setF={setF} />
    <h3>Fiscal · Evidências</h3>
    <div className="form">
      <label>Nota fiscal de origem (id do movimento)<input type="number" value={f.nf_origem_id ?? ''} onChange={e => setF({ ...f, nf_origem_id: e.target.value ? Number(e.target.value) : null })} /></label>
      <label className="span3">Foto (URL/arquivo)<input value={f.foto ?? ''} onChange={e => setF({ ...f, foto: e.target.value })} /></label>
    </div>
    <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
  </Modal>
}

const TITULO_ESTADO: Record<string, string> = { ABERTO: 'Abertos', EM_TRIAGEM: 'Em triagem', EM_ATENDIMENTO: 'Em atendimento', AGUARDANDO_CLIENTE: 'Aguardando cliente', RESOLVIDO: 'Resolvidos', ENCERRADO: 'Encerrados', CANCELADO: 'Cancelados' }

export function Chamados() {
  const [kanban, setKanban] = useState<any | null>(null)
  const [lista, setLista] = useState<any[]>([])
  const [modo, setModo] = useState<'kanban' | 'lista'>('kanban')
  const [filtro, setFiltro] = useState({ prioridade: '', q: '' })
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [interacao, setInteracao] = useState<any | null>(null)
  const [arrastando, setArrastando] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`${B}/chamados/kanban`).then(setKanban).catch(e => setErro(e.message))
    const p = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))
    api<any[]>(`${B}/chamados?${p}`).then(setLista).catch(e => setErro(e.message))
  }, [filtro])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/chamados/${id}`).then(setDet).catch(e => setErro(e.message))
  const mover = async (c: any, estado: string) => {
    if (!c.transicoes.includes(estado)) { setErro(`Transição de ${c.estado} para ${estado} não permitida`); return }
    let observacao: string | null = null
    if (['RESOLVIDO', 'CANCELADO'].includes(estado)) {
      observacao = (await pedirTexto(estado === 'RESOLVIDO' ? 'Solução aplicada' : 'Motivo do cancelamento'))
      if (!observacao) return
    } else if (!(await confirmar(`Mover o chamado ${c.numero} para ${TITULO_ESTADO[estado]}?`))) return
    tentar(() => api(`${B}/chamados/${c.id}/mover`, { body: { estado, observacao } }), setErro, () => { carregar(); if (det?.id === c.id) abrir(c.id) })
  }
  const filtrar = (c: any) => (!filtro.prioridade || c.prioridade === filtro.prioridade) && (!filtro.q || c.assunto.toLowerCase().includes(filtro.q.toLowerCase()))
  const novo = { cliente_id: null, contato: '', canal: 'TELEFONE', assunto: '', descricao: '', produto_id: null, servico_id: null, numero_serie: '', nf_origem_id: null, foto: '', prioridade: 'MEDIA', politica_id: null, aberto_em: '' }
  const Card = ({ c }: { c: any }) => (
    <div draggable onDragStart={() => setArrastando(c)} onClick={() => abrir(c.id)} className={`clicavel kanban-cartao prioridade-${c.prioridade}`}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 4 }}><strong>#{c.numero}</strong><Prioridade p={c.prioridade} /></div>
      <div>{c.assunto}</div>
      <div className="muted" style={{ fontSize: 12 }}>{c.cliente}</div>
      <div className={c.sla.violacao_resolucao || c.sla.violacao_resposta ? 'vencido' : undefined} style={{ fontSize: 12, marginTop: 4 }}>
        SLA {num(c.sla.percentual_consumido, 0)}% · resolver até {dataHora(c.prazo_resolucao)}{c.sla.pausado ? ' · pausado' : ''}{c.nivel_escalonamento ? ` · nível ${c.nivel_escalonamento}` : ''}</div>
    </div>)
  return (
    <>
      <div className="topo"><h1>Chamados de assistência</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setModo(modo === 'kanban' ? 'lista' : 'kanban')}>{modo === 'kanban' ? 'Ver lista' : 'Ver kanban'}</button>
          <button className="primario" onClick={() => setForm(novo)}>Novo chamado</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Arraste o cartão entre as colunas para mudar a situação (só transições válidas). O prazo do SLA conta em horas úteis
        da política do cliente e pausa enquanto o chamado aguarda o cliente.</p>
      <div className="filtros">
        <input placeholder="Assunto ou nº de série" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} />
        <select aria-label="Prioridade" value={filtro.prioridade} onChange={e => setFiltro({ ...filtro, prioridade: e.target.value })}><option value="">Todas as prioridades</option>{PRIORIDADES.map(p => <option key={p} value={p}>{rotuloCodigo(p)}</option>)}</select>
      </div>
      {modo === 'kanban' && kanban && <div className="kanban">
        {kanban.colunas.map((col: any) => {
          const permitido = arrastando && kanban.transicoes[arrastando.estado]?.includes(col.estado)
          return <div key={col.estado} onDragOver={e => { if (permitido) e.preventDefault() }}
            onDrop={() => { if (arrastando) mover(arrastando, col.estado); setArrastando(null) }}
            className={`kanban-coluna${permitido ? ' destino' : ''}`}>
            <div className="kanban-titulo">{TITULO_ESTADO[col.estado]} <span className="muted">({col.cards.filter(filtrar).length})</span></div>
            {col.cards.filter(filtrar).map((c: any) => <Card key={c.id} c={c} />)}
          </div>
        })}
      </div>}
      {modo === 'lista' && <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Assunto</th><th>Cliente</th><th>Canal</th><th>Prioridade</th><th>Prazo resolução</th><th className="num">SLA</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className="clicavel" onClick={() => abrir(c.id)}>
          <td>{c.numero}</td><td>{c.assunto}</td><td>{c.cliente}</td><td>{c.canal}</td><td><Prioridade p={c.prioridade} /></td>
          <td>{dataHora(c.prazo_resolucao)}</td><td className="num">{num(c.sla.percentual_consumido, 0)}%</td><td><Situacao s={c.estado} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum chamado.</div>}</div>}

      {det && <Modal titulo={`Chamado ${det.numero} — ${det.assunto}`} onFechar={() => setDet(null)} largo>
        <div className="cards">
          <Kpi rotulo="Situação" valor={det.estado} />
          <Kpi rotulo="Primeira resposta até" valor={dataHora(det.prazo_resposta)} alerta={det.sla.violacao_resposta} />
          <Kpi rotulo="Resolução até" valor={dataHora(det.prazo_resolucao)} alerta={det.sla.violacao_resolucao} />
          <Kpi rotulo="Tempo útil decorrido" valor={`${num(det.sla.tempo_decorrido_horas, 1)} h`} />
        </div>
        <p>{det.descricao}</p>
        <p className="muted">Cliente {det.cliente} · canal {det.canal} · série {det.numero_serie ?? '—'} · NF origem {det.nf_origem_id ?? '—'}{det.foto ? ` · foto ${det.foto}` : ''}</p>
        {det.resolucao && <div className="aviso">{det.resolucao}</div>}
        <div className="botoes">
          {det.transicoes.map((t: string) => <button key={t} className="pequeno" onClick={() => mover(det, t)}>→ {TITULO_ESTADO[t]}</button>)}
          {!['RESOLVIDO', 'ENCERRADO', 'CANCELADO'].includes(det.estado) && <>
            <button className="pequeno" onClick={() => setForm({ ...det, aberto_em: '' })}>Editar</button>
            <button className="pequeno" onClick={() => setInteracao({ tipo: 'RESPOSTA', canal: det.canal, resumo: '' })}>Registrar interação</button></>}
        </div>
        <h3>Eventos</h3>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th>Canal</th><th>Responsável</th><th>Resumo</th></tr></thead>
          <tbody>{det.eventos.map((e: any) => <tr key={e.id}><td>{dataHora(e.data)}</td><td>{e.tipo}</td><td>{e.canal ?? '—'}</td><td>{e.responsavel}</td><td>{e.resumo}</td></tr>)}</tbody></table></div>
        {det.ordens.length > 0 && <p>Ordens de serviço: {det.ordens.map((o: any) => `OS ${o.numero} (${o.estado})`).join(', ')}</p>}
      </Modal>}

      {interacao && <Modal titulo="Interação com o cliente" onFechar={() => setInteracao(null)} estreito>
        <div className="form">
          <label>Tipo<select value={interacao.tipo} onChange={e => setInteracao({ ...interacao, tipo: e.target.value })}><option>RESPOSTA</option><option>INTERACAO</option></select></label>
          <label>Canal<select value={interacao.canal} onChange={e => setInteracao({ ...interacao, canal: e.target.value })}>{CANAIS.map(c => <option key={c}>{c}</option>)}</select></label>
          <label className="span4">Resumo<textarea value={interacao.resumo} onChange={e => setInteracao({ ...interacao, resumo: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/chamados/${det.id}/eventos`, { body: interacao }), setErro, () => { setInteracao(null); abrir(det.id); carregar() })}>Registrar</button></div>
      </Modal>}

      {form && <FormChamado inicial={form} onFechar={() => setForm(null)} onSalvo={() => { setForm(null); carregar(); if (det) abrir(det.id) }} />}
    </>
  )
}

// ---- Triagem técnica (ERP-0281) ----------------------------------------------------------------

export function Triagem() {
  const aux = useAux(['produtos', 'tecnicos'])
  const [lista, setLista] = useState<any[]>([])
  const [chamados, setChamados] = useState<any[]>([])
  const [estado, setEstado] = useState('ABERTA')
  const [form, setForm] = useState<any | null>(null)
  const [concluir, setConcluir] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/triagens${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/chamados?estado=ABERTO`).then(setChamados).catch(() => undefined)
  }, [estado])
  useEffect(carregar, [carregar])
  const salvar = () => {
    const corpo = { ...form, pecas: form.pecas.filter((p: any) => p.produto_id).map((p: any) => ({ produto_id: p.produto_id, quantidade: Number(p.quantidade) })), tecnico_id: nulo(form.tecnico_id), contrato_ativo: nulo(form.contrato_ativo) }
    tentar(() => api(form.id ? `${B}/triagens/${form.id}` : `${B}/triagens`, { method: form.id ? 'PUT' : 'POST', body: corpo }), setErro, () => { setForm(null); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Triagem técnica</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ chamado_id: null, sintoma: '', diagnostico_inicial: '', pecas: [], contrato_ativo: '', tecnico_id: null, criterios: [] })}>Triar chamado</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">A elegibilidade de garantia vem das garantias vigentes (série, produto ou serviço) ou da garantia legal de 90 dias da NF de origem.
        Concluir decide: garantia (OS sem custo), orçamento (aguarda o cliente) ou improcedente (resolve com justificativa).</p>
      <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="ABERTA">Abertas</option><option value="CONCLUIDA">Concluídas</option><option value="">Todas</option></select></div>
      <div className="tabela"><table>
        <thead><tr><th>Chamado</th><th>Cliente</th><th>Sintoma</th><th>Garantia</th><th>SLA contratado</th><th>Decisão</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(t => <tr key={t.id}><td>#{t.chamado_numero}</td><td>{t.cliente}</td><td>{t.sintoma}</td>
          <td>{t.elegivel_garantia ? <Situacao s="VIGENTE" /> : 'Não elegível'}</td><td>{t.sla_contratado}</td><td>{t.decisao ?? '—'}</td><td><Situacao s={t.estado} /></td>
          <td className="acoes">{t.estado === 'ABERTA' && <>
            <button className="pequeno" onClick={() => setForm({ ...t, pecas: t.pecas, criterios: t.criterios.map((c: any) => ({ validacao: c.validacao, resultado: c.resultado, observacao: c.observacao ?? '' })) })}>Editar</button>
            <button className="pequeno primario" onClick={() => setConcluir({ id: t.id, decisao: t.elegivel_garantia ? 'GARANTIA' : 'ORCAMENTO', justificativa: '', validade_dias: 15 })}>Concluir</button></>}</td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma triagem.</div>}</div>

      {form && <Modal titulo={form.id ? `Triagem do chamado #${form.chamado_numero}` : 'Nova triagem'} onFechar={() => setForm(null)} largo>
        {form.historico_item && <HistoricoItem h={form.historico_item} />}
        <div className="form">
          {!form.id && <label className="span2">Chamado<Sel itens={chamados} value={form.chamado_id} vazio="Chamado aberto…" rotulo={c => `#${c.numero} ${c.assunto} — ${c.cliente}`} onChange={v => setForm({ ...form, chamado_id: v })} /></label>}
          <label>Contrato ativo<input value={form.contrato_ativo ?? ''} onChange={e => setForm({ ...form, contrato_ativo: e.target.value })} /></label>
          <label>Responsável execução<Sel itens={aux('tecnicos')} value={form.tecnico_id} vazio="—" onChange={v => setForm({ ...form, tecnico_id: v })} /></label>
          <label className="span4">Sintoma<textarea value={form.sintoma} onChange={e => setForm({ ...form, sintoma: e.target.value })} /></label>
          <label className="span4">Diagnóstico inicial<textarea value={form.diagnostico_inicial ?? ''} onChange={e => setForm({ ...form, diagnostico_inicial: e.target.value })} /></label>
        </div>
        <h3>Peças necessárias</h3>
        {form.pecas.map((p: any, i: number) => <div key={i} className="form">
          <label className="span2">Produto<Sel itens={aux('produtos')} value={p.produto_id} vazio="Produto…" onChange={v => setForm({ ...form, pecas: form.pecas.map((x: any, j: number) => j === i ? { ...x, produto_id: v } : x) })} /></label>
          <label>Quantidade<input type="number" value={p.quantidade} onChange={e => setForm({ ...form, pecas: form.pecas.map((x: any, j: number) => j === i ? { ...x, quantidade: e.target.value } : x) })} /></label>
        </div>)}
        <div className="botoes"><button className="pequeno" onClick={() => setForm({ ...form, pecas: [...form.pecas, { produto_id: null, quantidade: 1 }] })}>Adicionar peça</button></div>
        <h3>Critérios</h3>
        <div className="tabela"><table><thead><tr><th>Validação</th><th>Resultado</th><th>Observação</th></tr></thead>
          <tbody>{(form.criterios.length ? form.criterios : ['Produto/serviço identificado', 'Dentro do prazo de garantia', 'Sem sinais de mau uso', 'Peças disponíveis'].map(v => ({ validacao: v, resultado: 'PENDENTE', observacao: '' }))).map((c: any, i: number, todos: any[]) => {
            const set = (k: string, v: any) => setForm({ ...form, criterios: todos.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td>{c.validacao}</td>
              <td><select value={c.resultado} onChange={e => set('resultado', e.target.value)}>{['PENDENTE', 'OK', 'NOK', 'NA'].map(r => <option key={r}>{r}</option>)}</select></td>
              <td><input value={c.observacao ?? ''} onChange={e => set('observacao', e.target.value)} /></td></tr>
          })}</tbody></table></div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}

      {concluir && <Modal titulo="Concluir triagem" onFechar={() => setConcluir(null)} estreito>
        <div className="form">
          <label className="span2">Decisão<select value={concluir.decisao} onChange={e => setConcluir({ ...concluir, decisao: e.target.value })}><option>GARANTIA</option><option>ORCAMENTO</option><option>IMPROCEDENTE</option></select></label>
          {concluir.decisao === 'ORCAMENTO' && <label>Validade (dias)<input type="number" value={concluir.validade_dias} onChange={e => setConcluir({ ...concluir, validade_dias: Number(e.target.value) })} /></label>}
          <label className="span4">Justificativa<textarea value={concluir.justificativa} onChange={e => setConcluir({ ...concluir, justificativa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={async () => (await confirmar(`Concluir como ${concluir.decisao}?`)) && tentar(() => api(`${B}/triagens/${concluir.id}/concluir`, { body: { ...concluir, justificativa: nulo(concluir.justificativa) } }), setErro, () => { setConcluir(null); carregar() })}>Concluir</button></div>
      </Modal>}
    </>
  )
}

// ---- Orçamento de serviços (ERP-0282) ------------------------------------------------------------

export function OrcamentosServico() {
  const aux = useAux(['clientes', 'produtos', 'servicos'])
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/orcamentos${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message)) }, [estado])
  useEffect(carregar, [carregar])
  const acao = async (o: any, a: string, texto: string, corpo?: any) => (await confirmar(texto)) && tentar(() => api(`${B}/orcamentos/${o.id}/${a}`, { method: 'POST', body: corpo }), setErro, carregar)
  const subtotal = form ? form.itens.reduce((s: number, i: any) => s + Number(i.quantidade || 0) * Number(i.preco_unitario || 0), 0) : 0
  const precoPadrao = (i: any) => i.tipo === 'SERVICO' ? aux('servicos').find(s => s.id === i.servico_id)?.preco_base : aux('produtos').find(p => p.id === i.produto_id)?.preco_venda
  return (
    <>
      <div className="topo"><h1>Orçamentos de serviço</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ cliente_id: null, chamado_id: null, validade: hoje(15), desconto: 0, observacao: '', itens: [] })}>Novo orçamento</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todos</option>{['RASCUNHO', 'ENVIADO', 'APROVADO', 'REPROVADO', 'CANCELADO'].map(s => <option key={s}>{s}</option>)}</select></div>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Cliente</th><th>Chamado</th><th>Validade</th><th className="num">Horas</th><th className="num">Subtotal</th><th className="num">Desconto</th><th className="num">ISS est.</th><th className="num">Total</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id}><td>{o.numero}</td><td>{o.cliente}</td><td>{o.chamado_id ?? '—'}</td>
          <td className={o.vencido && ['RASCUNHO', 'ENVIADO'].includes(o.estado) ? 'erro' : ''}>{dataBR(o.validade)}</td><td className="num">{num(o.horas_previstas, 1)}</td>
          <td className="num">{brl(o.subtotal)}</td><td className="num">{brl(o.desconto)}</td><td className="num">{brl(o.valor_iss)}</td><td className="num">{brl(o.total)}</td>
          <td><Situacao s={o.estado} />{o.os_id ? <div className="muted">OS gerada</div> : null}</td>
          <td className="acoes">
            {o.estado === 'RASCUNHO' && <><button className="pequeno" onClick={() => setForm({ ...o, observacao: o.observacao ?? '', itens: o.itens.map((i: any) => ({ tipo: i.tipo, servico_id: i.servico_id, produto_id: i.produto_id, descricao: i.descricao, quantidade: i.quantidade, preco_unitario: i.preco_unitario })) })}>Editar</button>
              <button className="pequeno" onClick={async () => await acao(o, 'enviar', 'Enviar ao cliente?')}>Enviar</button></>}
            {o.estado === 'ENVIADO' && <><button className="pequeno primario" onClick={async () => await acao(o, 'aprovar', 'Aprovar e gerar a OS?')}>Aprovar</button>
              <button className="pequeno" onClick={async () => { const m = await pedirTexto('Motivo da reprovação'); if (m) tentar(() => api(`${B}/orcamentos/${o.id}/reprovar`, { body: { motivo: m } }), setErro, carregar) }}>Reprovar</button></>}
            {['RASCUNHO', 'ENVIADO'].includes(o.estado) && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento'); if (m) tentar(() => api(`${B}/orcamentos/${o.id}/cancelar`, { body: { motivo: m } }), setErro, carregar) }}>Cancelar</button>}
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum orçamento.</div>}</div>

      {form && <Modal titulo={form.id ? `Orçamento ${form.numero}` : 'Novo orçamento'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label className="span2">Cliente<Sel itens={aux('clientes')} value={form.cliente_id} vazio="Cliente…" rotulo={i => i.nome} onChange={v => setForm({ ...form, cliente_id: v })} /></label>
          <label>Chamado de origem (id)<input type="number" value={form.chamado_id ?? ''} onChange={e => setForm({ ...form, chamado_id: e.target.value ? Number(e.target.value) : null })} /></label>
          <label>Validade da proposta<input type="date" value={form.validade} onChange={e => setForm({ ...form, validade: e.target.value })} /></label>
          <label className="span4">Escopo / observação<textarea value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>
        <div className="tabela"><table>
          <thead><tr><th>Tipo</th><th>Serviço / produto</th><th className="num">Qtd</th><th className="num">Preço</th><th className="num">Total</th><th></th></tr></thead>
          <tbody>{form.itens.map((it: any, i: number) => {
            const set = (k: string, v: any) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><select value={it.tipo} onChange={e => set('tipo', e.target.value)}><option>SERVICO</option><option>MATERIAL</option></select></td>
              <td>{it.tipo === 'SERVICO' ? <Sel itens={aux('servicos')} value={it.servico_id} vazio="Serviço…" onChange={v => set('servico_id', v)} />
                : <Sel itens={aux('produtos')} value={it.produto_id} vazio="Produto…" onChange={v => set('produto_id', v)} />}</td>
              <td><input type="number" style={{ width: 80 }} value={it.quantidade} onChange={e => set('quantidade', e.target.value)} /></td>
              <td><input type="number" step="0.01" style={{ width: 100 }} placeholder={String(precoPadrao(it) ?? '')} value={it.preco_unitario ?? ''} onChange={e => set('preco_unitario', nulo(e.target.value))} /></td>
              <td className="num">{brl(Number(it.quantidade || 0) * Number(it.preco_unitario ?? precoPadrao(it) ?? 0))}</td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, itens: form.itens.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody></table></div>
        <div className="form">
          <label>Desconto<input type="number" step="0.01" value={form.desconto} onChange={e => setForm({ ...form, desconto: e.target.value })} /></label>
          <div className="muted">Subtotal informado {brl(subtotal)} · preço vazio usa o do catálogo</div>
        </div>
        <div className="botoes">
          <button onClick={() => setForm({ ...form, itens: [...form.itens, { tipo: 'SERVICO', servico_id: null, produto_id: null, quantidade: 1, preco_unitario: null }] })}>Adicionar item</button>
          <button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/orcamentos/${form.id}` : `${B}/orcamentos`, { method: form.id ? 'PUT' : 'POST', body: { ...form, observacao: nulo(form.observacao) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Ordem de serviço em kanban (ERP-0283) -----------------------------------------------------------

const COLUNAS_OS = ['ABERTA', 'AGENDADA', 'EM_EXECUCAO', 'CONCLUIDA', 'ACEITA', 'FATURADA', 'ENCERRADA', 'CANCELADA']

export function OrdensServico() {
  const aux = useAux(['clientes', 'produtos', 'servicos', 'tecnicos'])
  const [lista, setLista] = useState<any[]>([])
  const [modo, setModo] = useState<'kanban' | 'lista'>('kanban')
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [agenda, setAgenda] = useState<any | null>(null)
  const [aceite, setAceite] = useState<any | null>(null)
  const [painelV10, setPainelV10] = useState<any | null>(null) // claude-2 — V10 pacote C2
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/ordens`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/ordens/${id}`).then(setDet).catch(e => setErro(e.message))
  const depois = (id?: number) => () => { carregar(); if (id) abrir(id) }
  const novo = { tipo: 'AVULSA', cliente_id: null, chamado_id: null, servico_id: null, endereco: '', descricao_escopo: '', atividades: [], materiais: [] }
  const salvar = () => tentar(() => api(form.id ? `${B}/ordens/${form.id}` : `${B}/ordens`, { method: form.id ? 'PUT' : 'POST', body: { ...form, endereco: nulo(form.endereco), local_id: nulo(form.local_id) } }), setErro, () => { setForm(null); carregar() })
  const Acoes = ({ o }: { o: any }) => <>
    {['ABERTA', 'AGENDADA'].includes(o.estado) && <button className="pequeno" onClick={e => { e.stopPropagation(); setAgenda({ id: o.id, tecnico_id: o.tecnico_id, inicio: `${hoje(1)}T09:00`, fim: `${hoje(1)}T11:00`, deslocamento_min: '' }) }}>Agendar</button>}
    {o.estado === 'AGENDADA' && <button className="pequeno primario" onClick={async e => { e.stopPropagation(); if (await confirmar('Iniciar a execução (check-in)?')) tentar(() => api(`${B}/ordens/${o.id}/iniciar`, { body: {} }), setErro, depois(o.id)) }}>Iniciar</button>}
    {o.estado === 'CONCLUIDA' && <button className="pequeno primario" onClick={e => { e.stopPropagation(); setAceite({ id: o.id, responsavel_cliente: '', assinatura: '', pendencias: '', observacao: '' }) }}>Aceite</button>}
    {!['ACEITA', 'FATURADA', 'ENCERRADA', 'CANCELADA'].includes(o.estado) && <button className="pequeno perigo" onClick={async e => { e.stopPropagation(); const m = await pedirTexto('Motivo do cancelamento (peças consumidas voltam ao estoque)'); if (m) tentar(() => api(`${B}/ordens/${o.id}/cancelar`, { body: { motivo: m } }), setErro, depois(o.id)) }}>Cancelar</button>}
  </>
  return (
    <>
      <div className="topo"><h1>Ordens de serviço</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setModo(modo === 'kanban' ? 'lista' : 'kanban')}>{modo === 'kanban' ? 'Ver lista' : 'Ver kanban'}</button>
          <button className="primario" onClick={() => setForm(novo)}>Nova OS</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      {modo === 'kanban' && <div className="kanban">
        {COLUNAS_OS.map(col => <div key={col} className="kanban-coluna">
          <div className="kanban-titulo">{rotuloCodigo(col)} <span className="muted">({lista.filter(o => o.estado === col).length})</span></div>
          {lista.filter(o => o.estado === col).map(o => <div key={o.id} className="clicavel kanban-cartao" onClick={() => abrir(o.id)}>
            <strong>OS {o.numero}</strong> <span className="muted">{o.tipo}{o.em_garantia ? ' · garantia' : ''}</span>
            <div>{o.cliente}</div>
            <div className="muted" style={{ fontSize: 12 }}>{o.tecnico ?? 'sem técnico'} · {dataHora(o.agendamento_inicio)}</div>
            <div className="botoes" style={{ marginTop: 4 }}><Acoes o={o} /></div>
          </div>)}
        </div>)}
      </div>}
      {modo === 'lista' && <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Tipo</th><th>Cliente</th><th>Técnico</th><th>Agendamento</th><th className="num">Previsto</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className="clicavel" onClick={() => abrir(o.id)}><td>{o.numero}</td><td>{o.tipo}</td><td>{o.cliente}</td><td>{o.tecnico ?? '—'}</td>
          <td>{dataHora(o.agendamento_inicio)}</td><td className="num">{brl(o.valor_previsto)}</td><td><Situacao s={o.estado} /></td><td className="acoes"><Acoes o={o} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma OS.</div>}</div>}

      {det && <Modal titulo={`OS ${det.numero} — ${det.cliente}`} onFechar={() => setDet(null)} largo>
        <ProcedimentoVigente entidade="OS_SERVICO" entidadeId={det.id} />
        <p>{det.descricao_escopo}</p>
        <p className="muted">{det.endereco} · técnico {det.tecnico ?? '—'} · {dataHora(det.agendamento_inicio)} a {dataHora(det.agendamento_fim)}{det.em_garantia ? ' · em garantia (sem cobrança)' : ''}</p>
        {det.faltas_material.length > 0 && <div className="alerta">Material indisponível: {det.faltas_material.map((f: any) => `${f.produto} (precisa ${f.necessario}, há ${f.disponivel})`).join('; ')}</div>}
        {det.aceite_em && <div className="aviso">Aceite de {det.responsavel_cliente} em {dataHora(det.aceite_em)}{det.pendencias_aceite ? ` · pendências: ${det.pendencias_aceite}` : ''}</div>}
        <div className="botoes"><Acoes o={det} />
          <button className="pequeno" onClick={() => setPainelV10(det)}>Pré-visita, agenda, kit e relatório</button>
          {['ABERTA', 'AGENDADA'].includes(det.estado) && !['GARANTIA', 'ORCAMENTO'].includes(det.tipo) && <button className="pequeno" onClick={() => setForm({ tipo: det.tipo, cliente_id: det.cliente_id, chamado_id: det.chamado_id, servico_id: det.servico_id, endereco: det.endereco, descricao_escopo: det.descricao_escopo, local_id: det.local_id, id: det.id,
            atividades: det.atividades.map((a: any) => ({ tarefa: a.tarefa, responsavel: a.responsavel, servico_id: a.servico_id, quantidade: a.quantidade, horas_previstas: a.horas_previstas, preco_unitario: a.preco_unitario })),
            materiais: det.materiais.map((m: any) => ({ produto_id: m.produto_id, quantidade_prevista: m.quantidade_prevista, preco_unitario: m.preco_unitario, cobrar: m.cobrar })) })}>Editar</button>}</div>
        <h3>Atividades</h3>
        <div className="tabela"><table><thead><tr><th>Tarefa</th><th>Responsável</th><th className="num">Previsto (h)</th><th className="num">Realizado (h)</th><th>Concluída</th><th></th></tr></thead>
          <tbody>{det.atividades.map((a: any) => <tr key={a.id}><td>{a.tarefa}</td><td>{a.responsavel ?? '—'}</td><td className="num">{num(a.horas_previstas, 2)}</td><td className="num">{num(a.horas_realizadas, 2)}</td><td>{a.concluida ? 'sim' : 'não'}</td>
            <td>{det.estado === 'EM_EXECUCAO' && <button className="pequeno" onClick={async () => { const h = await pedirTexto('Horas realizadas', String(a.horas_realizadas)); if (h != null) tentar(() => api(`${B}/ordens/${det.id}/atividades/${a.id}`, { method: 'PUT', body: { horas_realizadas: Number(h), concluida: true } }), setErro, depois(det.id)) }}>Apontar</button>}</td></tr>)}</tbody></table></div>
        <h3>Materiais</h3>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Previsto</th><th className="num">Consumido</th><th className="num">Devolvido</th><th className="num">Preço</th><th>Cobrar</th></tr></thead>
          <tbody>{det.materiais.map((m: any) => <tr key={m.id}><td>{aux('produtos').find(p => p.id === m.produto_id)?.descricao ?? m.produto_id}</td><td className="num">{num(m.quantidade_prevista, 2)}</td><td className="num">{num(m.quantidade_consumida, 2)}</td><td className="num">{num(m.quantidade_devolvida, 2)}</td><td className="num">{brl(m.preco_unitario)}</td><td>{m.cobrar ? 'sim' : 'não'}</td></tr>)}</tbody></table></div>
        <h3>Visitas e faturamento</h3>
        <p className="muted">{det.visitas.map((v: any) => `${dataHora(v.inicio)} (${v.estado})`).join(' · ') || 'Sem visitas'} {det.faturamentos.map((f: any) => `· faturamento ${f.numero} ${f.estado}`).join(' ')}</p>
      </Modal>}

      {form && <Modal titulo={form.id ? 'Editar OS' : 'Nova ordem de serviço'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}><option>AVULSA</option><option>CONTRATO</option></select></label>
          <label className="span2">Cliente<Sel itens={aux('clientes')} value={form.cliente_id} vazio="Cliente…" rotulo={i => i.nome} onChange={v => setForm({ ...form, cliente_id: v })} /></label>
          <label>Serviço principal<Sel itens={aux('servicos')} value={form.servico_id} vazio="—" onChange={v => setForm({ ...form, servico_id: v })} /></label>
          <label className="span2">Endereço (vazio = do cliente)<input value={form.endereco ?? ''} onChange={e => setForm({ ...form, endereco: e.target.value })} /></label>
          <label>Chamado (id)<input type="number" value={form.chamado_id ?? ''} onChange={e => setForm({ ...form, chamado_id: e.target.value ? Number(e.target.value) : null })} /></label>
          <label className="span4">Descrição do escopo<textarea value={form.descricao_escopo} onChange={e => setForm({ ...form, descricao_escopo: e.target.value })} /></label>
        </div>
        <h3>Atividades</h3>
        {form.atividades.map((a: any, i: number) => {
          const set = (k: string, v: any) => setForm({ ...form, atividades: form.atividades.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
          return <div key={i} className="form">
            <label className="span2">Tarefa<input value={a.tarefa} onChange={e => set('tarefa', e.target.value)} /></label>
            <label>Serviço<Sel itens={aux('servicos')} value={a.servico_id} vazio="—" onChange={v => set('servico_id', v)} /></label>
            <label>Horas previstas<input type="number" value={a.horas_previstas} onChange={e => set('horas_previstas', e.target.value)} /></label>
          </div>
        })}
        <h3>Materiais reservados</h3>
        {form.materiais.map((m: any, i: number) => {
          const set = (k: string, v: any) => setForm({ ...form, materiais: form.materiais.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
          return <div key={i} className="form">
            <label className="span2">Produto<Sel itens={aux('produtos')} value={m.produto_id} vazio="Produto…" onChange={v => set('produto_id', v)} /></label>
            <label>Quantidade<input type="number" value={m.quantidade_prevista} onChange={e => set('quantidade_prevista', e.target.value)} /></label>
            <label className="check"><input type="checkbox" checked={m.cobrar} onChange={e => set('cobrar', e.target.checked)} />Cobrar</label>
          </div>
        })}
        <div className="botoes">
          <button onClick={() => setForm({ ...form, atividades: [...form.atividades, { tarefa: '', servico_id: null, horas_previstas: 0, quantidade: 1, preco_unitario: 0 }] })}>Adicionar atividade</button>
          <button onClick={() => setForm({ ...form, materiais: [...form.materiais, { produto_id: null, quantidade_prevista: 1, cobrar: true }] })}>Adicionar material</button>
          <button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}

      {agenda && <Modal titulo="Agendar visita do técnico" onFechar={() => setAgenda(null)} estreito>
        <div className="form">
          <label className="span2">Técnico<Sel itens={aux('tecnicos')} value={agenda.tecnico_id} vazio="Técnico…" onChange={v => setAgenda({ ...agenda, tecnico_id: v })} /></label>
          <label>Início<input type="datetime-local" value={agenda.inicio} onChange={e => setAgenda({ ...agenda, inicio: e.target.value })} /></label>
          <label>Fim<input type="datetime-local" value={agenda.fim} onChange={e => setAgenda({ ...agenda, fim: e.target.value })} /></label>
          <label>Deslocamento (min)<input type="number" placeholder="padrão do técnico" value={agenda.deslocamento_min} onChange={e => setAgenda({ ...agenda, deslocamento_min: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/ordens/${agenda.id}/agendar`, { body: { ...agenda, deslocamento_min: agenda.deslocamento_min === '' ? null : Number(agenda.deslocamento_min) } }), setErro, () => { const id = agenda.id; setAgenda(null); depois(id)() })}>Agendar</button></div>
      </Modal>}

      {painelV10 && <PainelOs os={painelV10} onFechar={() => setPainelV10(null)} onMudou={() => { carregar(); abrir(painelV10.id) }} />}

      {aceite && <Modal titulo="Aceite do cliente" onFechar={() => setAceite(null)}>
        <div className="form">
          <label className="span2">Responsável do cliente<input value={aceite.responsavel_cliente} onChange={e => setAceite({ ...aceite, responsavel_cliente: e.target.value })} /></label>
          <label className="span2">Assinatura (nome digitado ou imagem)<input value={aceite.assinatura} onChange={e => setAceite({ ...aceite, assinatura: e.target.value })} /></label>
          <label className="span4">Pendências<input value={aceite.pendencias} onChange={e => setAceite({ ...aceite, pendencias: e.target.value })} /></label>
          <label className="span4">Observação do cliente<textarea value={aceite.observacao} onChange={e => setAceite({ ...aceite, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/ordens/${aceite.id}/aceitar`, { body: { ...aceite, pendencias: nulo(aceite.pendencias), observacao: nulo(aceite.observacao) } }), setErro, () => { const id = aceite.id; setAceite(null); depois(id)() })}>Registrar aceite</button></div>
      </Modal>}
    </>
  )
}

// ---- Agenda de técnicos (ERP-0284) -------------------------------------------------------------

export function AgendaTecnicos() {
  const aux = useAux(['clientes'])
  const [tecnicos, setTecnicos] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [dia, setDia] = useState(hoje(1))
  const [disp, setDisp] = useState<any | null>(null)
  const [visitas, setVisitas] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [visita, setVisita] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/tecnicos`).then(t => { setTecnicos(t); setSel((s: any) => t.find(x => x.id === s?.id) ?? t[0] ?? null) }).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const detalhar = useCallback(() => {
    if (!sel) return
    api(`${B}/tecnicos/${sel.id}/disponibilidade?data=${dia}`).then(setDisp).catch(e => setErro(e.message))
    api<any[]>(`${B}/visitas?tecnico_id=${sel.id}&de=${dia}&ate=${hoje(30)}`).then(setVisitas).catch(e => setErro(e.message))
  }, [sel, dia])
  useEffect(detalhar, [detalhar])
  return (
    <>
      <div className="topo"><h1>Agenda de técnicos</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ nome: '', telefone: '', regiao_ufs: '', habilidades: '', jornada_inicio: '08:00', jornada_fim: '17:00', deslocamento_padrao_min: 30, atende_fim_semana: false, ativo: true })}>Novo técnico</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Técnico</th><th>Jornada</th><th>Deslocamento</th><th>Região</th><th>Habilidades</th><th>Situação</th><th></th></tr></thead>
        <tbody>{tecnicos.map(t => <tr key={t.id} className={sel?.id === t.id ? 'selecionada' : ''} onClick={() => setSel(t)} style={{ cursor: 'pointer' }}>
          <td>{t.nome}</td><td>{t.jornada_inicio}–{t.jornada_fim}{t.atende_fim_semana ? ' + fds' : ''}</td><td>{t.deslocamento_padrao_min} min</td><td>{t.regiao_ufs || 'todas'}</td><td>{t.habilidades || 'todas'}</td>
          <td><Situacao s={t.ativo ? 'ATIVO' : 'CANCELADO'} /></td><td><button className="pequeno" onClick={e => { e.stopPropagation(); setForm(t) }}>Editar</button></td></tr>)}</tbody>
      </table>{tecnicos.length === 0 && <div className="vazio">Nenhum técnico.</div>}</div>
      {sel && <>
        <h2>{sel.nome}</h2>
        <div className="filtros">
          <label className="campo">Dia<input type="date" value={dia} onChange={e => setDia(e.target.value)} /></label>
          <button className="primario" onClick={() => setVisita({ tecnico_id: sel.id, cliente_id: null, endereco: '', inicio: `${dia}T09:00`, fim: `${dia}T10:00`, deslocamento_min: '', observacao: '' })}>Agendar visita avulsa</button>
        </div>
        {disp && (disp.util ? <p>Janelas livres em {dataBR(dia)}: {disp.livres.map((l: any) => `${l.inicio.slice(11, 16)}–${l.fim.slice(11, 16)}`).join(', ') || 'nenhuma'}</p>
          : <div className="aviso">{dataBR(dia)} não é dia útil no calendário da filial.</div>)}
        <div className="tabela"><table>
          <thead><tr><th>Início</th><th>Fim</th><th>Cliente</th><th>Endereço</th><th>OS</th><th>Desloc.</th><th>Situação</th><th></th></tr></thead>
          <tbody>{visitas.map(v => <tr key={v.id}><td>{dataHora(v.inicio)}</td><td>{v.fim.slice(11, 16)}</td><td>{v.cliente}</td><td>{v.endereco}</td><td>{v.os_numero ?? '—'}</td><td>{v.deslocamento_min} min</td><td><Situacao s={v.estado} /></td>
            <td>{v.estado === 'AGENDADA' && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento'); if (m) tentar(() => api(`${B}/visitas/${v.id}/cancelar`, { body: { motivo: m } }), setErro, detalhar) }}>Cancelar</button>}</td></tr>)}</tbody>
        </table>{visitas.length === 0 && <div className="vazio">Sem visitas a partir do dia.</div>}</div>
      </>}

      {form && <Modal titulo={form.id ? form.nome : 'Novo técnico'} onFechar={() => setForm(null)}>
        <div className="form">
          <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label>Telefone<input value={form.telefone ?? ''} onChange={e => setForm({ ...form, telefone: e.target.value })} /></label>
          <label>Região (UFs)<input placeholder="SP,RJ" value={form.regiao_ufs} onChange={e => setForm({ ...form, regiao_ufs: e.target.value })} /></label>
          <label>Jornada início<input type="time" value={form.jornada_inicio} onChange={e => setForm({ ...form, jornada_inicio: e.target.value })} /></label>
          <label>Jornada fim<input type="time" value={form.jornada_fim} onChange={e => setForm({ ...form, jornada_fim: e.target.value })} /></label>
          <label>Deslocamento padrão (min)<input type="number" value={form.deslocamento_padrao_min} onChange={e => setForm({ ...form, deslocamento_padrao_min: Number(e.target.value) })} /></label>
          <label className="check"><input type="checkbox" checked={form.atende_fim_semana} onChange={e => setForm({ ...form, atende_fim_semana: e.target.checked })} />Atende fim de semana</label>
          <label>Local de estoque do técnico (id, para o kit)<input type="number" value={form.local_id ?? ''} onChange={e => setForm({ ...form, local_id: e.target.value ? Number(e.target.value) : null })} /></label>
          <label className="span4">Habilidades (categorias)<input placeholder="INSTALACAO,MANUTENCAO_CORRETIVA" value={form.habilidades} onChange={e => setForm({ ...form, habilidades: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativo</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/tecnicos/${form.id}` : `${B}/tecnicos`, { method: form.id ? 'PUT' : 'POST', body: { ...form, telefone: nulo(form.telefone) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}

      {visita && <Modal titulo="Visita avulsa" onFechar={() => setVisita(null)} estreito>
        <div className="form">
          <label className="span2">Cliente<Sel itens={aux('clientes')} value={visita.cliente_id} vazio="Cliente…" rotulo={i => i.nome} onChange={v => setVisita({ ...visita, cliente_id: v })} /></label>
          <label>Início<input type="datetime-local" value={visita.inicio} onChange={e => setVisita({ ...visita, inicio: e.target.value })} /></label>
          <label>Fim<input type="datetime-local" value={visita.fim} onChange={e => setVisita({ ...visita, fim: e.target.value })} /></label>
          <label>Deslocamento (min)<input type="number" value={visita.deslocamento_min} onChange={e => setVisita({ ...visita, deslocamento_min: e.target.value })} /></label>
          <label className="span2">Observação<input value={visita.observacao} onChange={e => setVisita({ ...visita, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/visitas`, { body: { ...visita, endereco: nulo(visita.endereco), observacao: nulo(visita.observacao), deslocamento_min: visita.deslocamento_min === '' ? null : Number(visita.deslocamento_min) } }), setErro, () => { setVisita(null); detalhar() })}>Agendar</button></div>
      </Modal>}
    </>
  )
}

// ---- Execução e checklist (ERP-0285) -------------------------------------------------------------

export function ExecucaoChecklist() {
  const aux = useAux(['produtos'])
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('EM_ANDAMENTO')
  const [sel, setSel] = useState<any | null>(null)
  const [consumo, setConsumo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/execucoes${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message)) }, [estado])
  useEffect(carregar, [carregar])
  const abrir = (e: any) => setSel({ ...e, chegada: e.chegada?.slice(0, 16) ?? '', saida: e.saida?.slice(0, 16) ?? '', procedimentos: e.procedimentos ?? '', medicoes: e.medicoes ?? '', fotos_antes: e.fotos_antes ?? '', fotos_depois: e.fotos_depois ?? '' })
  const salvar = (concluir: boolean) => tentar(async () => {
    const r: any = await api(`${B}/execucoes/${sel.id}`, { method: 'PUT', body: {
      chegada: nulo(sel.chegada), saida: nulo(sel.saida), procedimentos: nulo(sel.procedimentos), medicoes: nulo(sel.medicoes), fotos_antes: nulo(sel.fotos_antes), fotos_depois: nulo(sel.fotos_depois),
      itens: sel.itens.map((i: any) => ({ id: i.id, resultado: i.tipo === 'MEDICAO' ? undefined : i.resultado, valor_medido: i.tipo === 'MEDICAO' ? nulo(i.valor_medido) : undefined, evidencia: nulo(i.evidencia) })),
    } })
    if (concluir) { await api(`${B}/execucoes/${sel.id}/concluir`, { method: 'POST' }); setSel(null) } else abrir({ ...sel, ...r })
  }, setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Execução e checklist</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">A execução nasce ao iniciar a OS, com o checklist do serviço. Medição fora da faixa reprova o item; item obrigatório reprovado ou sem
        evidência impede a conclusão. Peças consumidas saem do estoque do local da OS.</p>
      <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="EM_ANDAMENTO">Em andamento</option><option value="CONCLUIDA">Concluídas</option><option value="">Todas</option></select></div>
      <div className="tabela"><table>
        <thead><tr><th>OS</th><th>Cliente</th><th>Técnico</th><th>Chegada</th><th>Saída</th><th className="num">Horas</th><th>Checklist</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className="clicavel" onClick={() => abrir(e)}><td>{e.os_numero}</td><td>{e.cliente}</td><td>{e.tecnico ?? '—'}</td><td>{dataHora(e.chegada)}</td><td>{dataHora(e.saida)}</td><td className="num">{num(e.horas, 2)}</td>
          <td>{e.itens.filter((i: any) => i.resultado !== 'PENDENTE').length}/{e.itens.length}</td><td><Situacao s={e.estado} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma execução.</div>}</div>

      {sel && <Modal titulo={`Execução da OS ${sel.os_numero}`} onFechar={() => setSel(null)} largo>
        <div className="form">
          <label>Data chegada<input type="datetime-local" value={sel.chegada} onChange={e => setSel({ ...sel, chegada: e.target.value })} /></label>
          <label>Data saída<input type="datetime-local" value={sel.saida} onChange={e => setSel({ ...sel, saida: e.target.value })} /></label>
          <label className="span4">Procedimentos executados<textarea value={sel.procedimentos} onChange={e => setSel({ ...sel, procedimentos: e.target.value })} /></label>
          <label className="span4">Medições (texto livre)<textarea value={sel.medicoes} onChange={e => setSel({ ...sel, medicoes: e.target.value })} /></label>
          <label className="span2">Fotos antes<input value={sel.fotos_antes} onChange={e => setSel({ ...sel, fotos_antes: e.target.value })} /></label>
          <label className="span2">Fotos depois<input value={sel.fotos_depois} onChange={e => setSel({ ...sel, fotos_depois: e.target.value })} /></label>
        </div>
        <h3>Itens do checklist</h3>
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Faixa</th><th>Resultado / medição</th><th>Evidência</th></tr></thead>
          <tbody>{sel.itens.map((i: any, n: number) => {
            const set = (k: string, v: any) => setSel({ ...sel, itens: sel.itens.map((x: any, j: number) => j === n ? { ...x, [k]: v } : x) })
            return <tr key={i.id}><td>{i.criterio}{i.obrigatorio ? ' *' : ''}</td><td>{i.tipo === 'MEDICAO' ? `${i.minimo ?? '−∞'} a ${i.maximo ?? '∞'} ${i.unidade ?? ''}` : '—'}</td>
              <td>{i.tipo === 'MEDICAO' ? <><input type="number" style={{ width: 90 }} value={i.valor_medido ?? ''} onChange={e => set('valor_medido', e.target.value)} disabled={sel.estado !== 'EM_ANDAMENTO'} /> <Situacao s={i.resultado} /></>
                : <select value={i.resultado} onChange={e => set('resultado', e.target.value)} disabled={sel.estado !== 'EM_ANDAMENTO'}>{['PENDENTE', 'OK', 'NOK', 'NA'].map(r => <option key={r}>{r}</option>)}</select>}</td>
              <td><input value={i.evidencia ?? ''} placeholder={i.exige_evidencia ? 'obrigatória' : ''} onChange={e => set('evidencia', e.target.value)} disabled={sel.estado !== 'EM_ANDAMENTO'} /></td></tr>
          })}</tbody></table>{sel.itens.length === 0 && <div className="vazio">Serviço sem checklist.</div>}</div>
        <h3>Peças consumidas</h3>
        <p className="muted">{sel.materiais.filter((m: any) => m.quantidade_consumida > 0).map((m: any) => `${aux('produtos').find(p => p.id === m.produto_id)?.descricao ?? m.produto_id}: ${num(m.quantidade_consumida, 2)} (devolvido ${num(m.quantidade_devolvida, 2)})`).join(' · ') || 'Nenhuma'}</p>
        {sel.estado === 'EM_ANDAMENTO' && <div className="botoes">
          <button onClick={() => setConsumo({ produto_id: null, quantidade: 1, devolver: false })}>Consumir / devolver peça</button>
          <button onClick={() => salvar(false)}>Salvar</button>
          <button className="primario" onClick={async () => (await confirmar('Concluir a execução e a OS?')) && salvar(true)}>Concluir execução</button></div>}
      </Modal>}

      {consumo && <Modal titulo="Peças da OS" onFechar={() => setConsumo(null)} estreito>
        <div className="form">
          <label className="span2">Produto<Sel itens={aux('produtos')} value={consumo.produto_id} vazio="Produto…" onChange={v => setConsumo({ ...consumo, produto_id: v })} /></label>
          <label>Quantidade<input type="number" value={consumo.quantidade} onChange={e => setConsumo({ ...consumo, quantidade: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={consumo.devolver} onChange={e => setConsumo({ ...consumo, devolver: e.target.checked })} />Devolver ao estoque</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
          const r: any = consumo.devolver
            ? await api(`${B}/ordens/${sel.os_id}/devolver-material`, { body: { produto_id: consumo.produto_id, quantidade: Number(consumo.quantidade) } })
            : await api(`${B}/ordens/${sel.os_id}/consumir`, { body: { itens: [{ produto_id: consumo.produto_id, quantidade: Number(consumo.quantidade) }] } })
          setSel({ ...sel, materiais: r.materiais }); setConsumo(null)
        }, setErro)}>Confirmar</button></div>
      </Modal>}
    </>
  )
}

// ---- Faturamento de serviços (ERP-0287) -----------------------------------------------------------

export function FaturamentoServicos() {
  const aux = useAux(['condicoes', 'naturezas'])
  const [lista, setLista] = useState<any[]>([])
  const [pendentes, setPendentes] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [edit, setEdit] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/faturamentos`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/faturamentos/pendentes`).then(setPendentes).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Faturamento de serviços</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Só OS aceita pelo cliente e fora de garantia é faturada. NFS-e: o Fiscal emite e gera o título a receber; recibo: o Financeiro gera as parcelas
        pela condição de pagamento. Retenções sugeridas para tomador PJ (IRRF 1,5%, PIS/COFINS/CSLL 4,65%, dispensa abaixo de R$ 10) podem ser ajustadas no rascunho.</p>
      <h3>OS aceitas a faturar</h3>
      <div className="tabela"><table><thead><tr><th>OS</th><th>Cliente</th><th>Tipo</th><th className="num">Previsto</th><th></th></tr></thead>
        <tbody>{pendentes.map(o => <tr key={o.id}><td>{o.numero}</td><td>{o.cliente}</td><td>{o.tipo}</td><td className="num">{brl(o.valor_previsto)}</td>
          <td><button className="pequeno primario" onClick={() => setNovo({ os_id: o.id, documento: 'NFSE', condicao_pagamento_id: null, natureza_id: null, aplicar_retencoes: true })}>Faturar</button></td></tr>)}</tbody>
      </table>{pendentes.length === 0 && <div className="vazio">Nenhuma OS aguardando faturamento.</div>}</div>
      <h3>Faturamentos</h3>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>OS</th><th>Tomador</th><th>Doc.</th><th>Município</th><th>Código</th><th className="num">Serviços</th><th className="num">ISS</th><th className="num">Retenções</th><th className="num">Líquido</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(f => <tr key={f.id}><td>{f.numero}</td><td>{f.os_numero}</td><td>{f.tomador}</td><td>{f.documento}{f.nfse?.numero_nfse ? ` ${f.nfse.numero_nfse}` : ''}</td><td>{f.municipio_servico}</td><td>{f.codigo_servico}</td>
          <td className="num">{brl(f.valor_servicos)}</td><td className="num">{brl(f.valor_iss)}{f.iss_retido ? ' (ret.)' : ''}</td>
          <td className="num">{brl(f.retencao_irrf + f.retencao_pis + f.retencao_cofins + f.retencao_csll + f.retencao_inss)}</td><td className="num">{brl(f.valor_liquido)}</td>
          <td><Situacao s={f.estado} />{f.motivo && <div className="muted">{f.motivo}</div>}</td>
          <td className="acoes">
            {['RASCUNHO', 'REJEITADO'].includes(f.estado) && !f.nfse_id && <button className="pequeno" onClick={() => setEdit({ ...f })}>Ajustar</button>}
            {['RASCUNHO', 'REJEITADO'].includes(f.estado) && <button className="pequeno primario" onClick={async () => (await confirmar(`Emitir ${f.documento === 'NFSE' ? 'a NFS-e' : 'o recibo'} de ${brl(f.valor_liquido)}?`)) && tentar(() => api(`${B}/faturamentos/${f.id}/emitir`, { method: 'POST' }), setErro, carregar)}>Emitir</button>}
            {f.estado !== 'CANCELADO' && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Justificativa do cancelamento (mín. 15 caracteres)'); if (m) tentar(() => api(`${B}/faturamentos/${f.id}/cancelar`, { body: { motivo: m } }), setErro, carregar) }}>Cancelar</button>}
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum faturamento.</div>}</div>

      {novo && <Modal titulo="Faturar OS" onFechar={() => setNovo(null)} estreito>
        <div className="form">
          <label>Documento<select value={novo.documento} onChange={e => setNovo({ ...novo, documento: e.target.value })}><option value="NFSE">NFS-e</option><option value="RECIBO">Recibo</option></select></label>
          <label>Condição de pagamento<Sel itens={aux('condicoes')} value={novo.condicao_pagamento_id} vazio="—" onChange={v => setNovo({ ...novo, condicao_pagamento_id: v })} /></label>
          <label className="span2">Natureza financeira<Sel itens={aux('naturezas')} value={novo.natureza_id} vazio="—" onChange={v => setNovo({ ...novo, natureza_id: v })} /></label>
          <label className="check"><input type="checkbox" checked={novo.aplicar_retencoes} onChange={e => setNovo({ ...novo, aplicar_retencoes: e.target.checked })} />Aplicar retenções sugeridas</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/faturamentos`, { body: novo }), setErro, () => { setNovo(null); carregar() })}>Gerar rascunho</button></div>
      </Modal>}

      {edit && <Modal titulo={`Faturamento ${edit.numero}`} onFechar={() => setEdit(null)} largo>
        <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd</th><th className="num">Valor</th><th className="num">Total</th></tr></thead>
          <tbody>{edit.itens.map((i: any) => <tr key={i.id}><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num">{brl(i.valor_unitario)}</td><td className="num">{brl(i.total)}</td></tr>)}</tbody></table></div>
        <div className="form">
          <label>Município do serviço (IBGE)<input value={edit.municipio_servico} onChange={e => setEdit({ ...edit, municipio_servico: e.target.value })} /></label>
          <label>Condição de pagamento<Sel itens={aux('condicoes')} value={edit.condicao_pagamento_id} vazio="—" onChange={v => setEdit({ ...edit, condicao_pagamento_id: v })} /></label>
          <label>Desconto<input type="number" step="0.01" value={edit.desconto} onChange={e => setEdit({ ...edit, desconto: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={edit.iss_retido} onChange={e => setEdit({ ...edit, iss_retido: e.target.checked })} />ISS retido</label>
          {['retencao_irrf', 'retencao_pis', 'retencao_cofins', 'retencao_csll', 'retencao_inss'].map(k => <label key={k}>{k.replace('retencao_', 'Retenção ').toUpperCase()}<input type="number" step="0.01" value={edit[k]} onChange={e => setEdit({ ...edit, [k]: e.target.value })} /></label>)}
          <label className="span4">Discriminação<textarea value={edit.discriminacao} onChange={e => setEdit({ ...edit, discriminacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/faturamentos/${edit.id}`, { method: 'PUT', body: edit }), setErro, () => { setEdit(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Garantias de serviços (ERP-0288) --------------------------------------------------------------

export function Garantias() {
  const aux = useAux(['clientes', 'produtos', 'servicos'])
  const [lista, setLista] = useState<any[]>([])
  const [situacao, setSituacao] = useState('VIGENTE')
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/garantias${situacao ? `?situacao=${situacao}` : ''}`).then(setLista).catch(e => setErro(e.message)) }, [situacao])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/garantias/${id}`).then(setDet).catch(e => setErro(e.message))
  return (
    <>
      <div className="topo"><h1>Garantias de serviços</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ cliente_id: null, servico_id: null, produto_id: null, numero_serie: '', data_inicio: hoje(), prazo_dias: 90, cobertura: '', exclusoes: '' })}>Nova garantia</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">A garantia nasce no aceite da OS, pelo prazo do catálogo. Ocorrência fora da vigência é não coberta automaticamente.</p>
      <div className="filtros"><select value={situacao} onChange={e => setSituacao(e.target.value)}><option value="">Todas</option>{['VIGENTE', 'EXPIRADA', 'FUTURA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></div>
      <div className="tabela"><table>
        <thead><tr><th>Cliente</th><th>OS origem</th><th>Série</th><th>Início (aceite)</th><th>Fim</th><th className="num">Dias restantes</th><th>Cobertura</th><th>Ocorrências</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(g => <tr key={g.id} className="clicavel" onClick={() => abrir(g.id)}><td>{g.cliente}</td><td>{g.os_id ?? '—'}</td><td>{g.numero_serie ?? '—'}</td><td>{dataBR(g.data_inicio)}</td><td>{dataBR(g.data_fim)}</td>
          <td className="num">{g.dias_restantes}</td><td>{g.cobertura}</td><td>{g.ocorrencias.length}</td><td><Situacao s={g.situacao} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma garantia.</div>}</div>

      {det && <Modal titulo={`Garantia — ${det.cliente}`} onFechar={() => setDet(null)} largo>
        <p><Situacao s={det.situacao} /> {dataBR(det.data_inicio)} a {dataBR(det.data_fim)} ({det.prazo_dias} dias)</p>
        <p><strong>Cobertura:</strong> {det.cobertura}</p><p><strong>Exclusões:</strong> {det.exclusoes ?? '—'}</p>
        <div className="botoes">
          {det.estado !== 'CANCELADA' && <button className="pequeno" onClick={async () => { const p = await pedirTexto('Problema relatado'); if (p) tentar(() => api(`${B}/garantias/${det.id}/ocorrencias`, { body: { problema: p } }), setErro, () => { abrir(det.id); carregar() }) }}>Registrar ocorrência</button>}
          {det.estado !== 'CANCELADA' && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento'); if (m) tentar(() => api(`${B}/garantias/${det.id}/cancelar`, { body: { motivo: m } }), setErro, () => { abrir(det.id); carregar() }) }}>Cancelar garantia</button>}
        </div>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Problema</th><th>Decisão</th><th>Justificativa</th><th></th></tr></thead>
          <tbody>{det.ocorrencias.map((o: any) => <tr key={o.id}><td>{dataBR(o.data)}</td><td>{o.problema}</td><td><Situacao s={o.decisao} /></td><td>{o.justificativa ?? '—'}</td>
            <td>{o.decisao === 'EM_ANALISE' && <>
              <button className="pequeno primario" onClick={() => tentar(() => api(`${B}/garantias/${det.id}/ocorrencias/${o.id}/decidir`, { body: { decisao: 'COBERTA' } }), setErro, () => abrir(det.id))}>Coberta</button>
              <button className="pequeno" onClick={async () => { const j = await pedirTexto('Justificativa da negativa'); if (j) tentar(() => api(`${B}/garantias/${det.id}/ocorrencias/${o.id}/decidir`, { body: { decisao: 'NAO_COBERTA', justificativa: j } }), setErro, () => abrir(det.id)) }}>Não coberta</button></>}</td></tr>)}</tbody></table></div>
      </Modal>}

      {form && <Modal titulo="Nova garantia" onFechar={() => setForm(null)}>
        <div className="form">
          <label className="span2">Cliente<Sel itens={aux('clientes')} value={form.cliente_id} vazio="Cliente…" rotulo={i => i.nome} onChange={v => setForm({ ...form, cliente_id: v })} /></label>
          <label>Serviço<Sel itens={aux('servicos')} value={form.servico_id} vazio="—" onChange={v => setForm({ ...form, servico_id: v })} /></label>
          <label>Produto<Sel itens={aux('produtos')} value={form.produto_id} vazio="—" onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label>Número de série<input value={form.numero_serie} onChange={e => setForm({ ...form, numero_serie: e.target.value })} /></label>
          <label>Data início<input type="date" value={form.data_inicio} onChange={e => setForm({ ...form, data_inicio: e.target.value })} /></label>
          <label>Prazo (dias)<input type="number" value={form.prazo_dias} onChange={e => setForm({ ...form, prazo_dias: Number(e.target.value) })} /></label>
          <label className="span4">Cobertura<textarea value={form.cobertura} onChange={e => setForm({ ...form, cobertura: e.target.value })} /></label>
          <label className="span4">Exclusões<textarea value={form.exclusoes} onChange={e => setForm({ ...form, exclusoes: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/garantias`, { body: { ...form, numero_serie: nulo(form.numero_serie), exclusoes: nulo(form.exclusoes) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- SLA e escalonamento (ERP-0289) --------------------------------------------------------------

export function SlaEscalonamento() {
  const aux = useAux(['clientes'])
  const [politicas, setPoliticas] = useState<any[]>([])
  const [painel, setPainel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/sla/politicas`).then(setPoliticas).catch(e => setErro(e.message))
    api(`${B}/sla/painel`).then(setPainel).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  const nova = () => setForm({ codigo: '', descricao: '', contrato: '', cliente_id: null, expediente_inicio: '08:00', expediente_fim: '18:00', usa_calendario: true, ativo: true,
    regras: PRIORIDADES.map((p, i) => ({ prioridade: p, resposta_horas: [1, 4, 8, 16][i], resolucao_horas: [8, 16, 40, 80][i] })),
    niveis: [{ nivel: 1, percentual: 80, responsavel: 'Coordenação de atendimento' }, { nivel: 2, percentual: 100, responsavel: 'Gerência de serviços' }] })
  return (
    <>
      <div className="topo"><h1>SLA e escalonamento</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => tentar(async () => { const r: any = await api(`${B}/sla/verificar`, { method: 'POST' }); setMsg(`${r.escalonados.length} chamado(s) escalonado(s)`) }, setErro, carregar)}>Verificar e escalonar agora</button>
          <button className="primario" onClick={nova}>Nova política</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      {painel && <>
        <div className="cards"><Kpi rotulo="Chamados abertos" valor={painel.chamados.length} /><Kpi rotulo="Com SLA violado" valor={painel.violados} alerta={painel.violados > 0} /><Kpi rotulo="Em risco (≥ 80%)" valor={painel.em_risco} /></div>
        <div className="tabela"><table>
          <thead><tr><th>Alerta</th><th>Chamado</th><th>Cliente</th><th>Contrato</th><th>Prioridade</th><th>1ª resposta até</th><th>Resolução até</th><th className="num">Decorrido (h úteis)</th><th className="num">Consumido</th><th>Violação</th><th>Nível</th><th></th></tr></thead>
          <tbody>{painel.chamados.map((c: any) => <tr key={c.id} className={c.violacao_resolucao ? 'alerta' : ''}><td title={`Criticidade ${c.alerta?.criticidade} · recorrência ${c.alerta?.recorrencia}`}>{rotuloCodigo(c.alerta?.nivel_alerta ?? 'NORMAL')}{c.alerta?.reincidente ? ' · reincidente' : ''}{c.alerta?.reaberturas ? ` · ${c.alerta.reaberturas} reabertura(s)` : ''}</td><td>#{c.numero} {c.assunto}</td><td>{c.cliente}</td><td>{c.contrato ?? '—'}</td><td><Prioridade p={c.prioridade} /></td>
            <td>{dataHora(c.prazo_resposta)}</td><td>{dataHora(c.prazo_resolucao)}</td><td className="num">{num(c.tempo_decorrido_horas, 1)}{c.pausado ? ' (pausado)' : ''}</td><td className="num">{num(c.percentual_consumido, 0)}%</td>
            <td>{[c.violacao_resposta && 'resposta', c.violacao_resolucao && 'resolução'].filter(Boolean).join(', ') || '—'}</td><td>{c.nivel_escalonamento}</td>
            <td><button className="pequeno" onClick={async () => { const r = await pedirTexto('Escalonar para (responsável)'); const m = r && (await pedirTexto('Motivo')); if (r && m) tentar(() => api(`${B}/chamados/${c.id}/escalonar`, { body: { responsavel: r, motivo: m } }), setErro, carregar) }}>Escalonar</button></td></tr>)}</tbody>
        </table>{painel.chamados.length === 0 && <div className="vazio">Nenhum chamado aberto.</div>}</div>
      </>}
      <h2>Políticas</h2>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Descrição</th><th>Contrato / cliente</th><th>Expediente</th><th>Prazos (resposta/resolução h)</th><th>Níveis</th><th></th></tr></thead>
        <tbody>{politicas.map(p => <tr key={p.id}><td>{p.codigo}</td><td>{p.descricao}</td><td>{p.contrato ?? '—'} {p.cliente_id ? `· ${aux('clientes').find(c => c.id === p.cliente_id)?.nome ?? p.cliente_id}` : '· padrão'}</td>
          <td>{p.usa_calendario ? `${p.expediente_inicio}–${p.expediente_fim}, dias úteis` : '24×7'}</td>
          <td>{p.regras.map((r: any) => `${r.prioridade} ${r.resposta_horas}/${r.resolucao_horas}`).join(' · ')}</td>
          <td>{p.niveis.map((n: any) => `${n.nivel}: ${n.percentual}% ${n.responsavel}`).join(' · ')}</td>
          <td><button className="pequeno" onClick={() => setForm({ ...p, contrato: p.contrato ?? '' })}>Editar</button></td></tr>)}</tbody>
      </table>{politicas.length === 0 && <div className="vazio">Sem política: vale o SLA padrão (crítica 1/8 h, alta 4/16, média 8/40, baixa 16/80, 08–18 h em dias úteis).</div>}</div>

      {form && <Modal titulo={form.id ? `Política ${form.codigo}` : 'Nova política de SLA'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Contrato<input value={form.contrato} onChange={e => setForm({ ...form, contrato: e.target.value })} /></label>
          <label className="span2">Cliente (vazio = padrão)<Sel itens={aux('clientes')} value={form.cliente_id} vazio="Padrão da empresa" rotulo={i => i.nome} onChange={v => setForm({ ...form, cliente_id: v })} /></label>
          <label>Expediente início<input type="time" value={form.expediente_inicio} onChange={e => setForm({ ...form, expediente_inicio: e.target.value })} /></label>
          <label>Expediente fim<input type="time" value={form.expediente_fim} onChange={e => setForm({ ...form, expediente_fim: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.usa_calendario} onChange={e => setForm({ ...form, usa_calendario: e.target.checked })} />Horas úteis (calendário da filial)</label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativa</label>
        </div>
        <div className="tabela"><table><thead><tr><th>Prioridade</th><th>Primeira resposta (h)</th><th>Resolução (h)</th></tr></thead>
          <tbody>{form.regras.map((r: any, i: number) => <tr key={r.prioridade}><td><Prioridade p={r.prioridade} /></td>
            <td><input type="number" value={r.resposta_horas} onChange={e => setForm({ ...form, regras: form.regras.map((x: any, j: number) => j === i ? { ...x, resposta_horas: e.target.value } : x) })} /></td>
            <td><input type="number" value={r.resolucao_horas} onChange={e => setForm({ ...form, regras: form.regras.map((x: any, j: number) => j === i ? { ...x, resolucao_horas: e.target.value } : x) })} /></td></tr>)}</tbody></table></div>
        <h3>Escalonamentos</h3>
        <div className="tabela"><table><thead><tr><th>Nível</th><th>% do prazo consumido</th><th>Responsável</th><th></th></tr></thead>
          <tbody>{form.niveis.map((n: any, i: number) => {
            const set = (k: string, v: any) => setForm({ ...form, niveis: form.niveis.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><input type="number" style={{ width: 60 }} value={n.nivel} onChange={e => set('nivel', Number(e.target.value))} /></td>
              <td><input type="number" value={n.percentual} onChange={e => set('percentual', e.target.value)} /></td>
              <td><input value={n.responsavel} onChange={e => set('responsavel', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, niveis: form.niveis.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody></table></div>
        <div className="botoes">
          <button onClick={() => setForm({ ...form, niveis: [...form.niveis, { nivel: form.niveis.length + 1, percentual: 150, responsavel: '' }] })}>Adicionar nível</button>
          <button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/sla/politicas/${form.id}` : `${B}/sla/politicas`, { method: form.id ? 'PUT' : 'POST', body: { ...form, contrato: nulo(form.contrato) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Portal de atendimento ao cliente (ERP-0290) -----------------------------------------------------

export function PortalAtendimento() {
  const aux = useAux(['clientes', 'produtos'])
  const [cliente, setCliente] = useState<number | null>(null)
  const [dados, setDados] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { if (cliente) api(`${B}/portal/${cliente}`).then(setDados).catch(e => setErro(e.message)) }, [cliente])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Portal de atendimento</h1>
        {cliente && <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setNovo({ assunto: '', descricao: '', contato: '', produto_id: null, numero_serie: '', prioridade: 'MEDIA', foto: '' })}>Abrir chamado</button></div>}</div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Visão do cliente, operada pelo atendimento: chamados, garantias ativas, visitas programadas e faturas em aberto. O acesso
        direto do cliente com login próprio depende do portal externo (fora deste módulo).</p>
      <div className="filtros"><Sel itens={aux('clientes')} value={cliente} vazio="Selecione o cliente…" rotulo={i => i.nome} onChange={setCliente} /></div>
      {dados && <>
        <div className="cards">
          <Kpi rotulo="Chamados em aberto" valor={dados.chamados.filter((c: any) => !['RESOLVIDO', 'ENCERRADO', 'CANCELADO'].includes(c.status)).length} />
          <Kpi rotulo="Garantias ativas" valor={dados.garantias_ativas.length} />
          <Kpi rotulo="Visitas programadas" valor={dados.visitas_programadas.length} />
          <Kpi rotulo="Faturas pendentes" valor={brl(dados.faturas_pendentes.reduce((s: number, f: any) => s + f.saldo, 0))} alerta={dados.faturas_pendentes.some((f: any) => f.vencida)} />
        </div>
        <h3>Meus chamados</h3>
        <div className="tabela"><table><thead><tr><th>Código</th><th>Assunto</th><th>Status</th><th>Atualização</th><th>Previsão de solução</th></tr></thead>
          <tbody>{dados.chamados.map((c: any) => <tr key={c.id}><td>#{c.codigo}</td><td>{c.assunto}</td><td><Situacao s={c.status} /></td><td>{dataHora(c.atualizacao)}</td><td>{dataHora(c.prazo_resolucao)}</td></tr>)}</tbody></table>
          {dados.chamados.length === 0 && <div className="vazio">Nenhum chamado.</div>}</div>
        <h3>Garantias ativas</h3>
        <p className="muted">{dados.garantias_ativas.map((g: any) => `${g.cobertura}${g.numero_serie ? ` (série ${g.numero_serie})` : ''} até ${dataBR(g.data_fim)}`).join(' · ') || 'Nenhuma'}</p>
        <h3>Visitas programadas</h3>
        <p className="muted">{dados.visitas_programadas.map((v: any) => `${dataHora(v.inicio)}–${v.fim.slice(11, 16)} em ${v.endereco ?? '—'}`).join(' · ') || 'Nenhuma'}</p>
        <h3>Faturas pendentes</h3>
        <div className="tabela"><table><thead><tr><th>Título</th><th>Vencimento</th><th className="num">Saldo</th></tr></thead>
          <tbody>{dados.faturas_pendentes.map((f: any) => <tr key={f.id} className={f.vencida ? 'alerta' : ''}><td>{f.numero}</td><td>{dataBR(f.vencimento)}</td><td className="num">{brl(f.saldo)}</td></tr>)}</tbody></table></div>
        <p>Contato do suporte: {dados.contato_suporte.telefone ?? '—'} · {dados.contato_suporte.email ?? '—'}</p>
      </>}
      {novo && <Modal titulo="Abrir chamado pelo portal" onFechar={() => setNovo(null)}>
        <div className="form">
          <label className="span4">Assunto<input value={novo.assunto} onChange={e => setNovo({ ...novo, assunto: e.target.value })} /></label>
          <label className="span4">Descrição<textarea value={novo.descricao} onChange={e => setNovo({ ...novo, descricao: e.target.value })} /></label>
          <label>Produto<Sel itens={aux('produtos')} value={novo.produto_id} vazio="—" onChange={v => setNovo({ ...novo, produto_id: v })} /></label>
          <label>Número de série<input value={novo.numero_serie} onChange={e => setNovo({ ...novo, numero_serie: e.target.value })} /></label>
          <label>Prioridade<select value={novo.prioridade} onChange={e => setNovo({ ...novo, prioridade: e.target.value })}>{PRIORIDADES.map(p => <option key={p}>{p}</option>)}</select></label>
          <label>Contato<input value={novo.contato} onChange={e => setNovo({ ...novo, contato: e.target.value })} /></label>
          <label className="span4">Foto (URL)<input value={novo.foto} onChange={e => setNovo({ ...novo, foto: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/portal/${cliente}/chamados`, { body: { ...novo, contato: nulo(novo.contato), numero_serie: nulo(novo.numero_serie), foto: nulo(novo.foto) } }), setErro, () => { setNovo(null); carregar() })}>Enviar</button></div>
      </Modal>}
    </>
  )
}
