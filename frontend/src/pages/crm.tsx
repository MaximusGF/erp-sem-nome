// Comercial, CRM e vendas (Atlas ERP-0181 a ERP-0196 e itens de caderno do comercial) — claude-1
import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, brl, dataBR, hoje, num } from '../api'
import Modal from '../components/Modal'
import { avisar, confirmar as confirmarDialogo, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const B = '/crm'
async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const confirmar = async (texto: string) => await confirmarDialogo(texto)
const pedir = async (texto: string) => (await pedirTexto(texto)) || ''
const VERDE = ['QUALIFICADO', 'CONVERTIDO', 'GANHA', 'ENVIADO', 'ACEITO', 'CONVERTIDO', 'ATIVA', 'CONSUMIDA', 'CONFERIDA', 'FATURADA',
  'EXPEDIDA', 'ENTREGUE', 'CONCLUIDA', 'VIGENTE', 'PUBLICADO', 'PAGA', 'GERADO', 'LIVRE', 'ATIVO', 'COBERTA']
const VERMELHO = ['DESQUALIFICADO', 'PERDIDA', 'RECUSADO', 'CANCELADO', 'CANCELADA', 'EXPIRADA', 'ESTORNADA', 'ENCERRADO', 'BLOQUEADO',
  'INATIVO', 'SEM_COMPRA', 'NAO_COBERTA']
const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${VERDE.includes(s) ? 'FATURADO' : VERMELHO.includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
const nulo = (v: any) => (v === '' || v === undefined ? null : v)

function useAux(quais: string[]) {
  const [aux, setAux] = useState<Record<string, any[]>>({})
  useEffect(() => {
    const urls: Record<string, string> = {
      clientes: '/cadastros/parceiros', produtos: '/cadastros/produtos', vendedores: '/cadastros/vendedores',
      condicoes: '/cadastros/condicoes-pagamento', tabelas: '/movimentos/tabelas-preco', locais: '/estoque/locais',
      canais: `${B}/canais`, equipes: `${B}/equipes`, estagios: `${B}/estagios`, regioes: '/cadastros/regioes',
      grupos: '/cadastros/grupos-estoque',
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
const Eventos = ({ eventos }: { eventos: any[] }) => eventos?.length ? <>
  <h3>Histórico</h3>
  <div className="tabela"><table><thead><tr><th>Data</th><th>Ação</th><th>De</th><th>Para</th><th>Motivo</th></tr></thead>
    <tbody>{eventos.map(e => <tr key={e.id}><td>{dataBR(e.data)} {String(e.data).slice(11, 16)}</td><td>{e.acao}</td><td>{e.de ?? '—'}</td><td>{e.para ?? '—'}</td><td>{e.motivo ?? ''}</td></tr>)}</tbody></table></div>
</> : null

type ItemProduto = { configuracao_id?: number | null; produto_id: number | null; quantidade: number; desconto_percentual: number; preco?: number | null }
function GradeProdutos({ itens, setItens, produtos, rotuloPreco = 'Preço (vazio = tabela)' }: { itens: ItemProduto[]; setItens: (i: ItemProduto[]) => void; produtos: any[]; rotuloPreco?: string }) {
  const set = (i: number, k: string, v: any) => setItens(itens.map((x, j) => j === i ? { ...x, [k]: v } : x))
  return <>
    <div className="tabela"><table>
      <thead><tr><th>Produto</th><th className="num">Quantidade</th><th className="num">{rotuloPreco}</th><th className="num">Desconto %</th><th></th></tr></thead>
      <tbody>{itens.map((it, i) => <tr key={i}>
        <td>{it.configuracao_id ? <span>Item configurado nº {it.configuracao_id} <span className="muted">(preço congelado)</span></span> : <Sel itens={produtos} value={it.produto_id} vazio="Produto…" onChange={v => set(i, 'produto_id', v)} />}</td>
        <td><input type="number" style={{ width: 90 }} value={it.configuracao_id ? 1 : it.quantidade} disabled={!!it.configuracao_id} onChange={e => set(i, 'quantidade', e.target.value)} /></td>
        <td><input type="number" step="0.01" style={{ width: 100 }} value={it.preco ?? ''} disabled={!!it.configuracao_id} onChange={e => set(i, 'preco', e.target.value === '' ? null : e.target.value)} /></td>
        <td><input type="number" step="0.01" style={{ width: 80 }} value={it.desconto_percentual} onChange={e => set(i, 'desconto_percentual', e.target.value)} /></td>
        <td><button className="pequeno" onClick={() => setItens(itens.filter((_, j) => j !== i))}>×</button></td></tr>)}</tbody>
    </table></div>
    <div className="botoes"><button onClick={() => setItens([...itens, { produto_id: null, quantidade: 1, desconto_percentual: 0, preco: null }])}>Adicionar produto</button></div>
  </>
}

// ---- Leads (ERP-0181) -------------------------------------------------------------------------------------------

const ORIGENS = ['SITE', 'INDICACAO', 'FEIRA', 'REDES', 'ARQUITETO', 'LOJA', 'OUTRO']
const TIPOS_ATIVIDADE = ['LIGACAO', 'EMAIL', 'REUNIAO', 'VISITA', 'TAREFA', 'WHATSAPP']

export function Leads() {
  const aux = useAux(['vendedores', 'canais', 'clientes'])
  const [lista, setLista] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ estado: '', q: '' })
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [ativ, setAtiv] = useState<any | null>(null)
  const [conv, setConv] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const p = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v))
    api<any[]>(`${B}/leads?${p}`).then(setLista).catch(e => setErro(e.message))
  }, [filtro])
  useEffect(carregar, [carregar])
  // V10-COM-01: ao digitar documento, e-mail ou telefone, procura o cliente ja cadastrado e o vendedor da carteira
  const [sugestao, setSugestao] = useState<any | null>(null)
  const chave = form && !form.id ? `${form.documento ?? ''}|${form.email ?? ''}|${form.telefone ?? ''}` : ''
  useEffect(() => {
    setSugestao(null)
    if (!form || form.id) return
    const p = new URLSearchParams()
    if ((form.documento ?? '').replace(/\D/g, '').length >= 11) p.set('documento', form.documento)
    if ((form.email ?? '').includes('@')) p.set('email', form.email)
    if ((form.telefone ?? '').replace(/\D/g, '').length >= 8) p.set('telefone', form.telefone)
    if (![...p.keys()].length) return
    const t = setTimeout(() => api<any>(`${B}/leads/sugestao-cliente?${p}`).then(setSugestao).catch(() => setSugestao(null)), 400)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chave])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/leads/${id}`).then(setDet).catch(e => setErro(e.message))
  const novo = { nome: '', empresa: '', documento: '', email: '', telefone: '', origem: 'SITE', canal_id: null, vendedor_id: null, cliente_id: null, interesse: '', valor_estimado: 0, moeda: 'BRL', data_operacao: hoje(), observacao: '' }
  const salvar = () => tentar(() => api(form.id ? `${B}/leads/${form.id}` : `${B}/leads`, {
    method: form.id ? 'PUT' : 'POST', body: { ...form, documento: nulo(form.documento), email: nulo(form.email), telefone: nulo(form.telefone) },
  }), setErro, () => { setForm(null); carregar() })
  const acao = (caminho: string, body?: any) => tentar(() => api(`${B}/leads/${det.id}/${caminho}`, { body: body ?? {} }), setErro, () => { abrir(det.id); carregar() })
  return <>
    <div className="topo"><h1>Leads</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Novo lead</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <input placeholder="Nome, empresa ou e-mail" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} />
      <select value={filtro.estado} onChange={e => setFiltro({ ...filtro, estado: e.target.value })}><option value="">Todas as situações</option>
        {['NOVO', 'EM_QUALIFICACAO', 'QUALIFICADO', 'DESQUALIFICADO', 'CONVERTIDO'].map(s => <option key={s}>{s}</option>)}</select>
    </div>
    <div className="tabela"><table>
      <thead><tr><th>Nº</th><th>Nome</th><th>Empresa</th><th>Contato</th><th>Origem</th><th>Vendedor</th><th className="num">Potencial</th><th className="num">Pontos</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(l => <tr key={l.id} className="clicavel" onClick={() => abrir(l.id)}>
        <td>{l.numero}</td><td>{l.nome}</td><td>{l.empresa}</td><td>{l.email ?? l.telefone}</td><td>{l.origem}</td><td>{l.vendedor ?? '—'}</td>
        <td className="num">{brl(l.valor_estimado)}</td><td className="num">{l.pontuacao}</td><td><Situacao s={l.estado} /></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum lead.</div>}</div>

    {form && <Modal titulo={form.id ? `Lead ${form.numero}` : 'Novo lead'} onFechar={() => setForm(null)} largo>
      <h3>Contexto corporativo</h3>
      <div className="form">
        <label>Vendedor responsável<Sel itens={aux('vendedores')} value={form.vendedor_id} vazio="—" onChange={v => setForm({ ...form, vendedor_id: v })} /></label>
        <label>Canal<Sel itens={aux('canais')} value={form.canal_id} vazio="—" onChange={v => setForm({ ...form, canal_id: v })} /></label>
        <label>Cliente (se já cadastrado)<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={form.cliente_id} vazio="—" onChange={v => setForm({ ...form, cliente_id: v })} /></label>
        <label>Moeda<select value={form.moeda} onChange={e => setForm({ ...form, moeda: e.target.value })}>{['BRL', 'USD', 'EUR'].map(m => <option key={m}>{m}</option>)}</select></label>
        <label>Data<input type="date" value={form.data_operacao} onChange={e => setForm({ ...form, data_operacao: e.target.value })} /></label>
      </div>
      <h3>Identificação e operação</h3>
      {sugestao?.cliente && <div className="aviso">
        Já existe cadastro: <b>{sugestao.cliente.nome}</b> (encontrado por {sugestao.cliente.encontrado_por}).
        {sugestao.vendedor_carteira ? <> Carteira de <b>{sugestao.vendedor_carteira.nome}</b>.</> : <> Sem vendedor na carteira.</>}
        <div className="botoes"><button className="pequeno" onClick={() => { setForm({ ...form, cliente_id: sugestao.cliente.id, vendedor_id: sugestao.vendedor_carteira?.id ?? form.vendedor_id, nome: form.nome || sugestao.cliente.nome }); setSugestao(null) }}>Usar este cliente{sugestao.vendedor_carteira ? ' e o vendedor da carteira' : ''}</button></div>
      </div>}
      <div className="form">
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label className="span2">Empresa<input value={form.empresa ?? ''} onChange={e => setForm({ ...form, empresa: e.target.value })} /></label>
        <label>CPF/CNPJ<input value={form.documento ?? ''} onChange={e => setForm({ ...form, documento: e.target.value })} /></label>
        <label>E-mail<input value={form.email ?? ''} onChange={e => setForm({ ...form, email: e.target.value })} /></label>
        <label>Telefone<input value={form.telefone ?? ''} onChange={e => setForm({ ...form, telefone: e.target.value })} /></label>
        <label>Origem<select value={form.origem} onChange={e => setForm({ ...form, origem: e.target.value })}>{ORIGENS.map(o => <option key={o}>{o}</option>)}</select></label>
        <label className="span2">Interesse<input value={form.interesse ?? ''} onChange={e => setForm({ ...form, interesse: e.target.value })} /></label>
        <label>Valor estimado<input type="number" step="0.01" value={form.valor_estimado} onChange={e => setForm({ ...form, valor_estimado: e.target.value })} /></label>
        <label className="span4">Observação<textarea value={form.observacao ?? ''} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}

    {det && <Modal titulo={`Lead ${det.numero} — ${det.nome}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Situação" valor={det.estado} /><Kpi rotulo="Pontuação" valor={det.pontuacao} /><Kpi rotulo="Potencial" valor={brl(det.valor_estimado)} /></div>
      <p className="muted">{det.empresa} · {det.email ?? ''} {det.telefone ?? ''} · {det.interesse ?? 'sem interesse informado'}</p>
      {det.motivo && <div className="aviso">{det.motivo}</div>}
      {(det.avisos ?? []).map((x: string) => <div key={x} className="aviso">{x}</div>)}
      {['NOVO', 'EM_QUALIFICACAO', 'QUALIFICADO'].includes(det.estado) && <div className="botoes">
        <button className="pequeno" onClick={() => setForm({ ...det })}>Editar</button>
        <button className="pequeno" onClick={() => setAtiv({ tipo: 'LIGACAO', assunto: '', data_prevista: hoje(), data_realizada: '', resultado: '' })}>Registrar atividade</button>
        {det.estado !== 'QUALIFICADO' && <button className="pequeno" onClick={() => acao('qualificar')}>Qualificar</button>}
        {det.estado === 'QUALIFICADO' && <button className="pequeno primario" onClick={() => setConv({ cliente_id: det.cliente_id, titulo: '', data_fechamento_prevista: '' })}>Converter em oportunidade</button>}
        <button className="pequeno perigo" onClick={async () => { const m = await pedir('Motivo da desqualificação'); if (m) acao('desqualificar', { motivo: m }) }}>Desqualificar</button>
      </div>}
      <h3>Atividades</h3>
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>Assunto</th><th>Prevista</th><th>Realizada</th><th>Resultado</th><th>Situação</th><th></th></tr></thead>
        <tbody>{det.atividades.map((a: any) => <tr key={a.id}><td>{a.tipo}</td><td>{a.assunto}</td><td>{dataBR(a.data_prevista)}</td><td>{dataBR(a.data_realizada)}</td><td>{a.resultado}</td><td><Situacao s={a.estado} /></td>
          <td>{a.estado === 'PENDENTE' && <button className="pequeno" onClick={async () => { const r = await pedir('Resultado do contato'); if (r) tentar(() => api(`${B}/atividades/${a.id}/concluir`, { body: { resultado: r, data_realizada: hoje() } }), setErro, () => abrir(det.id)) }}>Concluir</button>}</td></tr>)}</tbody></table></div>
      <Eventos eventos={det.eventos} />
    </Modal>}

    {ativ && <Modal titulo="Atividade" onFechar={() => setAtiv(null)} estreito>
      <div className="form">
        <label>Tipo<select value={ativ.tipo} onChange={e => setAtiv({ ...ativ, tipo: e.target.value })}>{TIPOS_ATIVIDADE.map(t => <option key={t}>{t}</option>)}</select></label>
        <label className="span2">Assunto<input value={ativ.assunto} onChange={e => setAtiv({ ...ativ, assunto: e.target.value })} /></label>
        <label>Prevista<input type="date" value={ativ.data_prevista} onChange={e => setAtiv({ ...ativ, data_prevista: e.target.value })} /></label>
        <label>Realizada em<input type="date" value={ativ.data_realizada} onChange={e => setAtiv({ ...ativ, data_realizada: e.target.value })} /></label>
        <label>Das<input type="time" value={ativ.hora_inicio ?? ''} onChange={e => setAtiv({ ...ativ, hora_inicio: e.target.value })} /></label>
        <label>Até<input type="time" value={ativ.hora_fim ?? ''} onChange={e => setAtiv({ ...ativ, hora_fim: e.target.value })} /></label>
        <label className="span2">Resultado<input value={ativ.resultado} onChange={e => setAtiv({ ...ativ, resultado: e.target.value })} /></label>
        <label className="span2">Exceção de horário sobreposto (justificativa)<input value={ativ.justificativa_sobreposicao ?? ''} onChange={e => setAtiv({ ...ativ, justificativa_sobreposicao: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/leads/${det.id}/atividades`, { body: { ...ativ, data_realizada: nulo(ativ.data_realizada), resultado: nulo(ativ.resultado), hora_inicio: nulo(ativ.hora_inicio ?? ''), hora_fim: nulo(ativ.hora_fim ?? ''), justificativa_sobreposicao: nulo(ativ.justificativa_sobreposicao ?? '') } }), setErro, () => { setAtiv(null); abrir(det.id) })}>Registrar</button></div>
    </Modal>}

    {conv && <Modal titulo="Converter em oportunidade" onFechar={() => setConv(null)} estreito>
      <div className="form">
        <label className="span2">Cliente<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={conv.cliente_id} vazio="Selecione…" onChange={v => setConv({ ...conv, cliente_id: v })} /></label>
        <label className="span2">Título<input value={conv.titulo} onChange={e => setConv({ ...conv, titulo: e.target.value })} /></label>
        <label>Previsão de fechamento<input type="date" value={conv.data_fechamento_prevista} onChange={e => setConv({ ...conv, data_fechamento_prevista: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/leads/${det.id}/converter`, { body: { cliente_id: conv.cliente_id, titulo: nulo(conv.titulo), data_fechamento_prevista: nulo(conv.data_fechamento_prevista) } }), setErro, () => { setConv(null); abrir(det.id); carregar() })}>Converter</button></div>
    </Modal>}
  </>
}

// ---- Oportunidades em kanban (ERP-0182) -------------------------------------------------------------------------

export function Oportunidades() {
  const aux = useAux(['clientes', 'vendedores', 'canais', 'equipes', 'produtos', 'tabelas', 'condicoes'])
  const [kanban, setKanban] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [ganhar, setGanhar] = useState<any | null>(null)
  const [arrastando, setArrastando] = useState<any | null>(null)
  const [vendedor, setVendedor] = useState<number | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`${B}/oportunidades/kanban${vendedor ? `?vendedor_id=${vendedor}` : ''}`).then(setKanban).catch(e => setErro(e.message))
  }, [vendedor])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/oportunidades/${id}`).then(setDet).catch(e => setErro(e.message))
  const mover = async (card: any, col: any) => {
    if (card.estado !== 'ABERTA') return
    if (col.tipo === 'GANHO') { abrir(card.id).then(() => setGanhar({ id: card.id, condicao_pagamento_id: null })); return }
    if (col.tipo === 'PERDIDO') {
      const motivo = await pedir('Motivo da perda'); if (!motivo) return
      tentar(() => api(`${B}/oportunidades/${card.id}/perder`, { body: { motivo } }), setErro, carregar); return
    }
    tentar(() => api(`${B}/oportunidades/${card.id}/mover`, { body: { estagio_id: col.id } }), setErro, carregar)
  }
  const novo = { titulo: '', cliente_id: null, vendedor_id: null, equipe_id: null, canal_id: null, valor_estimado: 0, data_fechamento_prevista: '', tabela_preco_id: null, moeda: 'BRL', concorrente: '', observacao: '', produtos: [] }
  const salvar = () => tentar(() => api(form.id ? `${B}/oportunidades/${form.id}` : `${B}/oportunidades`, {
    method: form.id ? 'PUT' : 'POST', body: { ...form, data_fechamento_prevista: nulo(form.data_fechamento_prevista), concorrente: nulo(form.concorrente),
      produtos: form.produtos.map((p: any) => ({ produto_id: p.produto_id, quantidade: p.quantidade, desconto_percentual: p.desconto_percentual, preco_unitario: nulo(p.preco) })) },
  }), setErro, () => { setForm(null); carregar() })
  return <>
    <div className="topo"><h1>Oportunidades</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Nova oportunidade</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    {kanban && <div className="cards"><Kpi rotulo="Pipeline aberto" valor={brl(kanban.pipeline)} /><Kpi rotulo="Pipeline ponderado" valor={brl(kanban.ponderado)} /></div>}
    <div className="filtros"><Sel itens={aux('vendedores')} value={vendedor} vazio="Todos os vendedores" onChange={setVendedor} /></div>
    <p className="muted">Arraste o cartão entre os estágios. Soltar em “Ganha” gera o pedido de venda; em “Perdida” pede o motivo.</p>
    {kanban && <div className="kanban">
      {kanban.colunas.map((col: any) => <div key={col.id} className="kanban-coluna" onDragOver={e => { if (arrastando) e.preventDefault() }}
        onDrop={() => { if (arrastando) mover(arrastando, col); setArrastando(null) }}>
        <div className="kanban-titulo" style={{ marginBottom: 0 }}>{col.nome} <span className="muted">({col.quantidade}) · {num(col.probabilidade, 0)}%</span></div>
        <div className="muted" style={{ fontSize: 12, marginBottom: 8 }}>{brl(col.valor)} · ponderado {brl(col.ponderado)}</div>
        {col.cards.map((c: any) => <div key={c.id} draggable={c.estado === 'ABERTA'} onDragStart={() => setArrastando(c)} onClick={() => abrir(c.id)}
          className={`clicavel kanban-cartao ${c.atrasada ? 'atrasado' : 'em-dia'}`}>
          <strong>#{c.numero}</strong> {c.titulo}
          <div className="muted" style={{ fontSize: 12 }}>{c.cliente}</div>
          <div style={{ fontSize: 12 }}>{brl(c.valor_estimado)}{c.data_fechamento_prevista ? ` · ${dataBR(c.data_fechamento_prevista)}` : ''}</div>
        </div>)}
      </div>)}
    </div>}

    {form && <Modal titulo={form.id ? `Oportunidade ${form.numero}` : 'Nova oportunidade'} onFechar={() => setForm(null)} largo>
      <h3>Contexto corporativo</h3>
      <div className="form">
        <label className="span2">Cliente<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={form.cliente_id} vazio="Selecione…" onChange={v => setForm({ ...form, cliente_id: v })} /></label>
        <label>Vendedor<Sel itens={aux('vendedores')} value={form.vendedor_id} vazio="—" onChange={v => setForm({ ...form, vendedor_id: v })} /></label>
        <label>Equipe<Sel itens={aux('equipes')} value={form.equipe_id} vazio="—" onChange={v => setForm({ ...form, equipe_id: v })} /></label>
        <label>Canal<Sel itens={aux('canais')} value={form.canal_id} vazio="—" onChange={v => setForm({ ...form, canal_id: v })} /></label>
        <label>Tabela de preço<Sel itens={aux('tabelas')} value={form.tabela_preco_id} vazio="Preço do produto" onChange={v => setForm({ ...form, tabela_preco_id: v })} /></label>
        <label>Moeda<select value={form.moeda} onChange={e => setForm({ ...form, moeda: e.target.value })}>{['BRL', 'USD', 'EUR'].map(m => <option key={m}>{m}</option>)}</select></label>
      </div>
      <h3>Identificação e operação</h3>
      <div className="form">
        <label className="span2">Título<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
        <label>Previsão de fechamento<input type="date" value={form.data_fechamento_prevista ?? ''} onChange={e => setForm({ ...form, data_fechamento_prevista: e.target.value })} /></label>
        <label>Concorrente<input value={form.concorrente ?? ''} onChange={e => setForm({ ...form, concorrente: e.target.value })} /></label>
      </div>
      <h3>Valores e cálculos</h3>
      <div className="form"><label>Valor estimado (sem produtos)<input type="number" step="0.01" value={form.valor_estimado} onChange={e => setForm({ ...form, valor_estimado: e.target.value })} /></label></div>
      <h3>Produtos</h3>
      <GradeProdutos itens={form.produtos} setItens={p => setForm({ ...form, produtos: p })} produtos={aux('produtos')} />
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}

    {det && !ganhar && <Modal titulo={`Oportunidade ${det.numero} — ${det.titulo}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Estágio" valor={det.estagio} /><Kpi rotulo="Valor" valor={brl(det.valor_estimado)} /><Kpi rotulo="Probabilidade" valor={`${num(det.probabilidade, 0)}%`} /><Kpi rotulo="Situação" valor={det.estado} /></div>
      <p className="muted">{det.cliente} · vendedor {det.vendedor ?? '—'}{det.motivo_perda ? ` · perda: ${det.motivo_perda}` : ''}{det.pedido ? ` · pedido de venda ${det.pedido.numero} (${det.pedido.status})` : ''}</p>
      {det.estado === 'ABERTA' && <div className="botoes">
        <button className="pequeno" onClick={() => setForm({ ...det, data_fechamento_prevista: det.data_fechamento_prevista ?? '', produtos: det.produtos.map((p: any) => ({ produto_id: p.produto_id, quantidade: p.quantidade, desconto_percentual: p.desconto_percentual, preco: p.preco_unitario })) })}>Editar</button>
        <button className="pequeno" onClick={async () => { const v = await pedir('Validade do orçamento (AAAA-MM-DD)'); if (v) tentar(() => api(`${B}/oportunidades/${det.id}/orcamento`, { body: { validade: v } }), setErro, () => abrir(det.id)) }}>Gerar orçamento</button>
        <button className="pequeno primario" onClick={() => setGanhar({ id: det.id, condicao_pagamento_id: null })}>Ganhar (gera pedido)</button>
        <button className="pequeno perigo" onClick={async () => { const m = await pedir('Motivo da perda'); if (m) tentar(() => api(`${B}/oportunidades/${det.id}/perder`, { body: { motivo: m } }), setErro, () => { abrir(det.id); carregar() }) }}>Perder</button>
      </div>}
      <h3>Produtos</h3>
      <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Qtd</th><th className="num">Preço</th><th className="num">Desc. %</th><th className="num">Total</th></tr></thead>
        <tbody>{det.produtos.map((p: any) => <tr key={p.id}><td>{p.codigo} {p.descricao}</td><td className="num">{num(p.quantidade, 2)}</td><td className="num">{brl(p.preco_unitario)}</td><td className="num">{num(p.desconto_percentual)}</td><td className="num">{brl(p.valor_total)}</td></tr>)}</tbody></table></div>
      {det.orcamentos.length > 0 && <p>Orçamentos: {det.orcamentos.map((o: any) => `${o.numero} v${o.versao} (${o.estado})`).join(', ')}</p>}
      <Eventos eventos={det.eventos} />
    </Modal>}

    {ganhar && <Modal titulo="Ganhar oportunidade" onFechar={() => setGanhar(null)} estreito>
      <p className="muted">Gera o pedido de venda com os produtos da oportunidade (aprovação e crédito seguem em Vendas).</p>
      <div className="form"><label className="span2">Condição de pagamento<Sel itens={aux('condicoes')} value={ganhar.condicao_pagamento_id} vazio="Selecione…" onChange={v => setGanhar({ ...ganhar, condicao_pagamento_id: v })} /></label></div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/oportunidades/${ganhar.id}/ganhar`, { body: { condicao_pagamento_id: ganhar.condicao_pagamento_id } }), setErro, () => { setGanhar(null); setDet(null); carregar() })}>Gerar pedido</button></div>
    </Modal>}
  </>
}

// ---- Carteira do vendedor (ERP-0183) -------------------------------------------------------------------------------

export function Carteira() {
  const aux = useAux(['vendedores', 'clientes'])
  const [vendedor, setVendedor] = useState<number | null>(null)
  const [visao, setVisao] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`${B}/carteira${vendedor ? `?vendedor_id=${vendedor}` : ''}`).then(setVisao).catch(e => setErro(e.message))
  }, [vendedor])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Carteira de clientes</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ vendedor_id: vendedor, cliente_id: null, inicio: hoje(), motivo: '' })}>Incluir cliente</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><Sel itens={aux('vendedores')} value={vendedor} vazio="Todos os vendedores" onChange={setVendedor} /></div>
    {visao && <>
      <div className="cards"><Kpi rotulo="Clientes" valor={visao.total_clientes} /><Kpi rotulo="Faturamento 12 meses" valor={brl(visao.faturamento_12m)} /><Kpi rotulo="Inativos ou sem compra" valor={visao.inativos} alerta={visao.inativos > 0} /><Kpi rotulo="Pipeline" valor={brl(visao.pipeline)} /></div>
      <div className="tabela"><table>
        <thead><tr><th>Cliente</th><th>Vendedor</th><th>Desde</th><th className="num">Faturamento 12m</th><th className="num">Margem 12m</th><th>Última compra</th><th className="num">Dias</th><th className="num">Oport.</th><th className="num">Orç.</th><th>Situação</th><th></th></tr></thead>
        <tbody>{visao.clientes.map((c: any) => <tr key={c.id}>
          <td>{c.cliente}</td><td>{c.vendedor}</td><td>{dataBR(c.desde)}</td><td className="num">{brl(c.faturamento_12m)}</td><td className="num">{brl(c.margem_12m)}</td>
          <td>{dataBR(c.ultima_compra) || '—'}</td><td className="num">{c.dias_sem_compra ?? '—'}</td><td className="num">{c.oportunidades_abertas}</td><td className="num">{c.orcamentos_abertos}</td><td><Situacao s={c.situacao} /></td>
          <td className="acoes"><button className="pequeno" onClick={async () => {
            const v = await pedir('Id do vendedor de destino'); const m = v && (await pedir('Motivo da transferência'))
            if (v && m) tentar(() => api(`${B}/carteira/${c.id}/transferir`, { body: { vendedor_id: Number(v), motivo: m } }), setErro, carregar)
          }}>Transferir</button>
            <button className="pequeno perigo" onClick={async () => { const m = await pedir('Motivo do encerramento'); if (m) tentar(() => api(`${B}/carteira/${c.id}/encerrar`, { body: { motivo: m } }), setErro, carregar) }}>Encerrar</button></td></tr>)}</tbody>
      </table>{visao.clientes.length === 0 && <div className="vazio">Nenhum cliente na carteira.</div>}</div>
    </>}
    {form && <Modal titulo="Incluir na carteira" onFechar={() => setForm(null)} estreito>
      <div className="form">
        <label className="span2">Vendedor<Sel itens={aux('vendedores')} value={form.vendedor_id} vazio="Selecione…" onChange={v => setForm({ ...form, vendedor_id: v })} /></label>
        <label className="span2">Cliente<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={form.cliente_id} vazio="Selecione…" onChange={v => setForm({ ...form, cliente_id: v })} /></label>
        <label>Desde<input type="date" value={form.inicio} onChange={e => setForm({ ...form, inicio: e.target.value })} /></label>
        <label className="span2">Motivo<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/carteira`, { body: { ...form, motivo: nulo(form.motivo) } }), setErro, () => { setForm(null); carregar() })}>Incluir</button></div>
    </Modal>}
  </>
}

// ---- QR do evento e check-in público (AUT-036, V10-MKT-02) -------------------------------------------------------------

function QrSvg({ modulos }: { modulos: string[] }) {
  const n = modulos.length
  return <svg viewBox={`-2 -2 ${n + 4} ${n + 4}`} style={{ width: 220, height: 220, background: '#fff' }} shapeRendering="crispEdges" role="img" aria-label="QR do check-in">
    {modulos.flatMap((linha, y) => [...linha].map((c, x) => c === '1' ? <rect key={`${x}-${y}`} x={x} y={y} width={1} height={1} fill="#000" /> : null))}
  </svg>
}

export function QrEvento() {
  const [eventos, setEventos] = useState<any[]>([])
  const [id, setId] = useState<number | null>(null)
  const [qr, setQr] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`${B}/eventos-marketing`).then(setEventos).catch(e => setErro(e.message)) }, [])
  useEffect(() => {
    setQr(null)
    if (!id) return
    api<any>(`${B}/eventos-marketing/${id}/qr`).then(async q => {
      const url = `${window.location.origin}${q.caminho}`
      const m = await api<any>(`${B}/eventos-marketing/qr-matriz?texto=${encodeURIComponent(url)}`)
      setQr({ ...q, url, modulos: m.modulos })
    }).catch(e => setErro(e.message))
  }, [id])
  return <>
    <div className="topo"><h1>QR do evento</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <p className="muted">Quem lê o QR abre o formulário de check-in, sem login. Só entra como lead quem marcar o consentimento para contato; a equipe qualifica o evento no módulo de Expansão e o lead aparece em Leads.</p>
    <div className="filtros"><select value={id ?? ''} onChange={e => setId(e.target.value ? Number(e.target.value) : null)}>
      <option value="">Escolha o evento…</option>{eventos.map(e => <option key={e.id} value={e.id}>{e.numero} — {e.titulo} ({rotuloCodigo(e.estado)})</option>)}</select></div>
    {qr && <div className="card" style={{ maxWidth: 360 }}>
      <h3>{qr.titulo}</h3>
      {!qr.aberto && <div className="aviso">O check-in só aceita registros com as inscrições abertas (situação: {rotuloCodigo(qr.estado)}).</div>}
      <QrSvg modulos={qr.modulos} />
      <p className="muted" style={{ wordBreak: 'break-all' }}>{qr.url}</p>
      <div className="botoes"><button onClick={() => navigator.clipboard?.writeText(qr.url)}>Copiar endereço</button><button onClick={() => window.print()}>Imprimir</button></div>
    </div>}
  </>
}

export function EventoPublico() {
  const { token } = useParams()
  const [ev, setEv] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [feito, setFeito] = useState<string>('')
  const [f, setF] = useState({ nome: '', email: '', telefone: '', interesse: '', consentimento_contato: false, site: '' })
  useEffect(() => {
    fetch(`/api/publico/eventos/${token}`).then(async r => { if (!r.ok) throw new Error('Evento não encontrado'); setEv(await r.json()) }).catch(e => setErro(e.message))
  }, [token])
  const enviar = async () => {
    setErro('')
    const r = await fetch(`/api/publico/eventos/${token}/checkin`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...f, email: f.email || null, telefone: f.telefone || null, interesse: f.interesse || null }) })
    const j = await r.json().catch(() => ({}))
    if (!r.ok) { setErro(typeof j.detail === 'string' ? j.detail : 'Confira os dados informados'); return }
    setFeito(j.ja_registrado ? 'Sua presença já estava registrada. Obrigado!' : 'Presença registrada. Obrigado!')
  }
  return <div style={{ maxWidth: 520, margin: '40px auto', padding: '0 16px' }}>
    <h1>{ev?.titulo ?? 'Check-in'}</h1>
    {ev && <p className="muted">{[ev.local, ev.data && dataBR(String(ev.data).slice(0, 10))].filter(Boolean).join(' · ')}</p>}
    {erro && <div className="erro">{erro}</div>}
    {feito ? <div className="card"><h3>{feito}</h3></div> : ev && (ev.aberto ? <div className="card">
      <div className="form">
        <label className="span4">Nome<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} autoComplete="name" /></label>
        <label className="span4">E-mail<input type="email" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} autoComplete="email" /></label>
        <label className="span4">Telefone<input type="tel" value={f.telefone} onChange={e => setF({ ...f, telefone: e.target.value })} autoComplete="tel" /></label>
        <label className="span4">Interesse<input value={f.interesse} onChange={e => setF({ ...f, interesse: e.target.value })} /></label>
        <div aria-hidden="true" style={{ position: 'absolute', left: -9999 }}><label>Não preencha<input tabIndex={-1} autoComplete="off" value={f.site} onChange={e => setF({ ...f, site: e.target.value })} /></label></div>
        <label className="span4"><span><input type="checkbox" checked={f.consentimento_contato} onChange={e => setF({ ...f, consentimento_contato: e.target.checked })} /> {ev.texto_consentimento}</span></label>
      </div>
      <div className="botoes"><button className="primario" onClick={enviar}>Registrar presença</button></div>
    </div> : <div className="aviso">O check-in deste evento não está aberto.</div>)}
  </div>
}

// ---- Ficha do arquiteto (V10-COM-05) ---------------------------------------------------------------------------------

export function FichaArquiteto() {
  const aux = useAux(['clientes'])
  const [id, setId] = useState<number | null>(null)
  const [ficha, setFicha] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [visita, setVisita] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    if (!id) { setFicha(null); return }
    api<any>(`${B}/arquitetos/${id}/ficha`).then(setFicha).catch(e => setErro(e.message))
  }, [id])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Ficha do arquiteto</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><Sel itens={aux('clientes')} value={id} vazio="Escolha o arquiteto…" onChange={setId} /></div>
    {ficha && <>
      <div className="cards"><Kpi rotulo="Obras" valor={ficha.obras.length} /><Kpi rotulo="Visitas" valor={ficha.visitas.length} />
        <Kpi rotulo="Próximo contato" valor={ficha.proximo_contato ? dataBR(ficha.proximo_contato) : '—'} alerta={ficha.avisos.length > 0} /></div>
      {ficha.avisos.map((x: string) => <div key={x} className="aviso">{x}</div>)}
      <div className="botoes" style={{ marginTop: 0 }}>
        <button className="primario" onClick={() => setForm({ preferencias: ficha.preferencias ?? '', proximo_contato: ficha.proximo_contato ?? '', autoriza_dados: ficha.autoriza_dados })}>Editar ficha</button>
        <button onClick={() => setVisita({ assunto: '', data_prevista: hoje() })}>Registrar visita</button>
      </div>
      <h3>Preferências</h3>
      {ficha.preferencias_ocultas ? <p className="muted">As preferências só aparecem para quem atende a carteira deste arquiteto.</p>
        : <p>{ficha.preferencias || <span className="muted">Nada registrado.</span>}</p>}
      <h3>Obras</h3>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Projeto</th></tr></thead>
        <tbody>{ficha.obras.map((o: any) => <tr key={o.id}><td>{o.codigo}</td><td>{o.nome_projeto}</td></tr>)}</tbody></table>
        {ficha.obras.length === 0 && <div className="vazio">Nenhuma obra.</div>}</div>
      <h3>Visitas</h3>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Assunto</th><th>Situação</th><th>Resultado</th></tr></thead>
        <tbody>{ficha.visitas.map((v: any) => <tr key={v.id}><td>{dataBR(v.data_prevista)}</td><td>{v.assunto}</td><td><Situacao s={v.estado} /></td><td>{v.resultado ?? ''}</td></tr>)}</tbody></table>
        {ficha.visitas.length === 0 && <div className="vazio">Nenhuma visita.</div>}</div>
    </>}
    {form && <Modal titulo="Ficha do arquiteto" onFechar={() => setForm(null)} estreito>
      <div className="form">
        <label className="span4">Preferências<textarea value={form.preferencias} onChange={e => setForm({ ...form, preferencias: e.target.value })} /></label>
        <label className="span2"><span><input type="checkbox" checked={form.autoriza_dados} onChange={e => setForm({ ...form, autoriza_dados: e.target.checked })} /> O arquiteto autorizou guardar estes dados (LGPD)</span></label>
        <label>Próximo contato<input type="date" value={form.proximo_contato ?? ''} onChange={e => setForm({ ...form, proximo_contato: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/arquitetos/${id}/ficha`, { method: 'PUT', body: { preferencias: nulo(form.preferencias), proximo_contato: nulo(form.proximo_contato), autoriza_dados: form.autoriza_dados } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
    </Modal>}
    {visita && <Modal titulo="Registrar visita" onFechar={() => setVisita(null)} estreito>
      <div className="form">
        <label className="span2">Assunto<input value={visita.assunto} onChange={e => setVisita({ ...visita, assunto: e.target.value })} /></label>
        <label>Data<input type="date" value={visita.data_prevista} onChange={e => setVisita({ ...visita, data_prevista: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/arquitetos/${id}/visitas`, { body: { tipo: 'VISITA', ...visita } }), setErro, () => { setVisita(null); carregar() })}>Registrar</button></div>
    </Modal>}
  </>
}

// ---- Orçamento interno com versões (ERP-0184) ---------------------------------------------------------------------

export function Orcamentos() {
  const aux = useAux(['clientes', 'vendedores', 'canais', 'produtos', 'tabelas', 'condicoes', 'locais'])
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/orcamentos${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [estado])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/orcamentos/${id}`).then(setDet).catch(e => setErro(e.message))
  const novo = { cliente_id: null, vendedor_id: null, canal_id: null, tabela_preco_id: null, condicao_pagamento_id: null, data_operacao: hoje(), validade: hoje(15), moeda: 'BRL', valor_frete: 0, observacao: '', itens: [{ produto_id: null, quantidade: 1, desconto_percentual: 0, preco: null }] }
  const salvar = () => tentar(() => api(form.id ? `${B}/orcamentos/${form.id}` : `${B}/orcamentos`, {
    method: form.id ? 'PUT' : 'POST', body: { ...form, itens: form.itens.map((i: any) => ({ produto_id: i.produto_id, quantidade: i.quantidade, desconto_percentual: i.desconto_percentual, preco_tabela: nulo(i.preco), ...(i.configuracao_id ? { configuracao_id: i.configuracao_id } : {}) })) },
  }), setErro, () => { setForm(null); carregar() })
  const acao = async (caminho: string, body?: any, pergunta?: string) => {
    if (pergunta && !(await confirmar(pergunta))) return
    tentar(() => api<any>(`${B}/orcamentos/${det.id}/${caminho}`, { body: body ?? {} }).then(r => r?.id && r.id !== det.id ? abrir(r.id) : abrir(det.id)), setErro, carregar)
  }
  const comMotivo = async (caminho: string, texto: string) => { const m = await pedir(texto); if (m) acao(caminho, { motivo: m }) }
  return <>
    <div className="topo"><h1>Orçamentos de venda</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Novo orçamento</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Vigentes (sem substituídos)</option>
      {['RASCUNHO', 'EM_APROVACAO', 'ENVIADO', 'ACEITO', 'RECUSADO', 'SUBSTITUIDO', 'CONVERTIDO', 'CANCELADO'].map(s => <option key={s}>{s}</option>)}</select></div>
    <div className="tabela"><table>
      <thead><tr><th>Nº / versão</th><th>Cliente</th><th>Vendedor</th><th>Validade</th><th className="num">Total</th><th className="num">Margem</th><th className="num">Maior desc.</th><th>Alçada</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(o => <tr key={o.id} className="clicavel" onClick={() => abrir(o.id)}>
        <td>{o.numero} v{o.versao}</td><td>{o.cliente}</td><td>{o.vendedor ?? '—'}</td><td>{dataBR(o.validade)}</td><td className="num">{brl(o.valor_total)}</td>
        <td className="num">{num(o.margem_percentual, 1)}%</td><td className="num">{num(o.maior_desconto)}%</td><td>{o.nivel_alcada ? `nível ${o.nivel_alcada}` : 'livre'}</td><td><Situacao s={o.estado} /></td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum orçamento.</div>}</div>

    {form && <Modal titulo={form.id ? `Orçamento ${form.numero} v${form.versao}` : 'Novo orçamento'} onFechar={() => setForm(null)} largo>
      <h3>Contexto corporativo</h3>
      <div className="form">
        <label className="span2">Cliente<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={form.cliente_id} vazio="Selecione…" onChange={v => setForm({ ...form, cliente_id: v })} /></label>
        <label>Vendedor<Sel itens={aux('vendedores')} value={form.vendedor_id} vazio="—" onChange={v => setForm({ ...form, vendedor_id: v })} /></label>
        <label>Canal<Sel itens={aux('canais')} value={form.canal_id} vazio="—" onChange={v => setForm({ ...form, canal_id: v })} /></label>
        <label>Tabela de preço<Sel itens={aux('tabelas')} value={form.tabela_preco_id} vazio="Preço do produto" onChange={v => setForm({ ...form, tabela_preco_id: v })} /></label>
        <label>Moeda<select value={form.moeda} onChange={e => setForm({ ...form, moeda: e.target.value })}>{['BRL', 'USD', 'EUR'].map(m => <option key={m}>{m}</option>)}</select></label>
        <label>Data<input type="date" value={form.data_operacao} onChange={e => setForm({ ...form, data_operacao: e.target.value })} /></label>
        <label>Validade<input type="date" value={form.validade} onChange={e => setForm({ ...form, validade: e.target.value })} /></label>
      </div>
      <h3>Valores e cálculos · Financeiro</h3>
      <div className="form">
        <label>Condição de pagamento<Sel itens={aux('condicoes')} value={form.condicao_pagamento_id} vazio="—" onChange={v => setForm({ ...form, condicao_pagamento_id: v })} /></label>
        <label>Frete<input type="number" step="0.01" value={form.valor_frete} onChange={e => setForm({ ...form, valor_frete: e.target.value })} /></label>
        <label className="span2">Observação<input value={form.observacao ?? ''} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
      </div>
      <h3>Itens do orçamento</h3>
      <p className="muted">O desconto é avaliado na política: acima do livre vai para a alçada; acima do máximo é recusado.</p>
      <GradeProdutos itens={form.itens} setItens={i => setForm({ ...form, itens: i })} produtos={aux('produtos')} rotuloPreco="Preço de tabela (vazio = tabela)" />
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button><button onClick={() => setForm(null)}>Cancelar</button></div>
    </Modal>}

    {det && <Modal titulo={`Orçamento ${det.numero} v${det.versao} — ${det.cliente}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Situação" valor={det.estado} /><Kpi rotulo="Total" valor={brl(det.valor_total)} /><Kpi rotulo="Margem" valor={`${num(det.margem_percentual, 1)}%`} alerta={det.margem_percentual < 0} /><Kpi rotulo="Alçada" valor={det.nivel_alcada ? `nível ${det.nivel_alcada}` : 'livre'} /></div>
      {det.motivo && <div className="aviso">{det.motivo}</div>}
      <div className="botoes">
        {det.estado === 'RASCUNHO' && <><button className="pequeno" onClick={() => setForm({ ...det, itens: det.itens.map((i: any) => ({ produto_id: i.produto_id, quantidade: i.quantidade, desconto_percentual: i.desconto_percentual, preco: i.preco_tabela, configuracao_id: i.configuracao_id })) })}>Editar</button>
          <button className="pequeno" onClick={async () => { const c = await pedir('Id da configuração FECHADA do configurador (IJP Intelligence)'); if (c) acao('levar-configuracao', { configuracao_id: Number(c) }) }}>Levar configuração</button>
          <button className="pequeno primario" onClick={() => acao('enviar')}>Enviar ao cliente</button></>}
        {det.estado === 'EM_APROVACAO' && <><button className="pequeno primario" onClick={() => acao('aprovar', {}, 'Aprovar o desconto deste orçamento?')}>Aprovar desconto</button>
          <button className="pequeno" onClick={() => comMotivo('reprovar', 'Motivo da reprovação')}>Reprovar</button></>}
        {det.estado === 'ENVIADO' && <><button className="pequeno primario" onClick={() => acao('aceitar')}>Cliente aceitou</button>
          <button className="pequeno" onClick={() => comMotivo('recusar', 'Motivo da recusa')}>Cliente recusou</button></>}
        {['EM_APROVACAO', 'ENVIADO', 'RECUSADO'].includes(det.estado) && <button className="pequeno" onClick={() => acao('nova-versao', {}, 'Gerar nova versão? A atual fica substituída.')}>Nova versão</button>}
        {det.estado === 'ACEITO' && <button className="pequeno primario" onClick={() => acao('converter', {}, 'Gerar o pedido de venda?')}>Converter em pedido</button>}
        {det.estado === 'ACEITO' && <button className="pequeno" onClick={async () => { const m = await pedir('Id da marca (deixe vazio se houver uma só)'); acao('formalizar', m ? { marca_id: Number(m) } : {}, 'Criar o rascunho na Central de Formalizações com esta versão?') }}>Formalizar</button>}
        {['RASCUNHO', 'EM_APROVACAO', 'ENVIADO', 'ACEITO'].includes(det.estado) && <button className="pequeno" onClick={async () => { const l = await pedir('Id do local de estoque para reservar'); if (l) tentar(() => api(`${B}/orcamentos/${det.id}/reservar`, { body: { local_id: Number(l) } }), setErro, () => abrir(det.id)) }}>Reservar estoque</button>}
        {!['CONVERTIDO', 'CANCELADO', 'SUBSTITUIDO'].includes(det.estado) && <button className="pequeno perigo" onClick={() => comMotivo('cancelar', 'Motivo do cancelamento')}>Cancelar</button>}
      </div>
      <div className="tabela"><table><thead><tr><th>#</th><th>Produto</th><th className="num">Qtd</th><th className="num">Tabela</th><th className="num">Desc. %</th><th className="num">Preço</th><th className="num">Total</th><th className="num">Margem</th><th>Desconto</th></tr></thead>
        <tbody>{det.itens.map((i: any) => <tr key={i.id}><td>{i.item}</td><td>{i.codigo} {i.descricao}</td><td className="num">{num(i.quantidade)}</td><td className="num">{brl(i.preco_tabela)}</td><td className="num">{num(i.desconto_percentual)}</td>
          <td className="num">{brl(i.preco_unitario)}</td><td className="num">{brl(i.valor_total)}</td><td className="num">{num(i.margem_percentual, 1)}%</td><td><Situacao s={i.situacao_desconto} /></td></tr>)}</tbody></table></div>
      <p>Versões: {det.versoes.map((v: any) => <button key={v.id} className="pequeno" onClick={() => abrir(v.id)}>v{v.versao} {v.estado}</button>)}</p>
      {det.reservas.length > 0 && <p className="muted">Reservas: {det.reservas.map((r: any) => `${r.quantidade} até ${dataBR(r.validade)} (${r.estado})`).join('; ')}</p>}
      {det.movimento_id && <p>Pedido de venda gerado: id {det.movimento_id}</p>}
      <Eventos eventos={det.eventos} />
    </Modal>}
  </>
}

// ---- Política de descontos e alçadas (caderno) --------------------------------------------------------------------

export function PoliticasDesconto() {
  const aux = useAux(['produtos', 'grupos', 'canais'])
  const [politicas, setPoliticas] = useState<any[]>([])
  const [alcadas, setAlcadas] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [alc, setAlc] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/politicas-desconto`).then(setPoliticas).catch(e => setErro(e.message))
    api<any[]>(`${B}/alcadas-desconto`).then(setAlcadas).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Política de descontos</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button className="primario" onClick={() => setForm({ nome: '', escopo: 'GERAL', produto_id: null, grupo_estoque_id: null, canal_id: null, desconto_livre: 0, desconto_maximo: 10, margem_minima: '', vigencia_inicio: '', vigencia_fim: '', ativo: true })}>Nova política</button>
      <button onClick={() => setAlc({ nivel: alcadas.length + 1, descricao: '', ate_percentual: 10, aprovador_id: null, ativo: true })}>Nova alçada</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <p className="muted">Vale a política mais específica: produto, grupo de estoque, canal e, por fim, a geral. O desconto livre também respeita o máximo do vendedor.</p>
    <div className="tabela"><table>
      <thead><tr><th>Nome</th><th>Escopo</th><th>Alvo</th><th className="num">Livre</th><th className="num">Máximo</th><th className="num">Margem mínima</th><th>Vigência</th><th>Situação</th><th></th></tr></thead>
      <tbody>{politicas.map(p => <tr key={p.id}><td>{p.nome}</td><td>{p.escopo}</td><td>{p.produto ?? p.grupo_estoque_id ?? p.canal_id ?? '—'}</td>
        <td className="num">{num(p.desconto_livre)}%</td><td className="num">{num(p.desconto_maximo)}%</td><td className="num">{p.margem_minima == null ? '—' : `${num(p.margem_minima)}%`}</td>
        <td>{dataBR(p.vigencia_inicio) || '…'} a {dataBR(p.vigencia_fim) || '…'}</td><td><Situacao s={p.ativo ? 'ATIVO' : 'CANCELADO'} /></td>
        <td><button className="pequeno" onClick={() => setForm({ ...p, margem_minima: p.margem_minima ?? '', vigencia_inicio: p.vigencia_inicio ?? '', vigencia_fim: p.vigencia_fim ?? '' })}>Editar</button></td></tr>)}</tbody>
    </table>{politicas.length === 0 && <div className="vazio">Sem política: vale o desconto máximo do vendedor.</div>}</div>
    <h3>Alçadas de aprovação</h3>
    <div className="tabela"><table><thead><tr><th>Nível</th><th>Descrição</th><th className="num">Aprova até</th><th>Aprovador (usuário)</th><th></th></tr></thead>
      <tbody>{alcadas.map(a => <tr key={a.id}><td>{a.nivel}</td><td>{a.descricao}</td><td className="num">{num(a.ate_percentual)}%</td><td>{a.aprovador_id ?? 'quem tiver permissão'}</td>
        <td><button className="pequeno" onClick={() => setAlc({ ...a })}>Editar</button></td></tr>)}</tbody></table></div>
    {form && <Modal titulo={form.id ? form.nome : 'Nova política'} onFechar={() => setForm(null)}>
      <div className="form">
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Escopo<select value={form.escopo} onChange={e => setForm({ ...form, escopo: e.target.value })}>{['GERAL', 'PRODUTO', 'GRUPO', 'CANAL'].map(x => <option key={x}>{x}</option>)}</select></label>
        {form.escopo === 'PRODUTO' && <label>Produto<Sel itens={aux('produtos')} value={form.produto_id} vazio="…" onChange={v => setForm({ ...form, produto_id: v })} /></label>}
        {form.escopo === 'GRUPO' && <label>Grupo<Sel itens={aux('grupos')} value={form.grupo_estoque_id} vazio="…" onChange={v => setForm({ ...form, grupo_estoque_id: v })} /></label>}
        {form.escopo === 'CANAL' && <label>Canal<Sel itens={aux('canais')} value={form.canal_id} vazio="…" onChange={v => setForm({ ...form, canal_id: v })} /></label>}
        <label>Desconto livre %<input type="number" step="0.01" value={form.desconto_livre} onChange={e => setForm({ ...form, desconto_livre: e.target.value })} /></label>
        <label>Desconto máximo %<input type="number" step="0.01" value={form.desconto_maximo} onChange={e => setForm({ ...form, desconto_maximo: e.target.value })} /></label>
        <label>Margem mínima %<input type="number" step="0.01" value={form.margem_minima} onChange={e => setForm({ ...form, margem_minima: e.target.value })} /></label>
        <label>Início<input type="date" value={form.vigencia_inicio} onChange={e => setForm({ ...form, vigencia_inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={form.vigencia_fim} onChange={e => setForm({ ...form, vigencia_fim: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} />Ativa</label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/politicas-desconto/${form.id}` : `${B}/politicas-desconto`, { method: form.id ? 'PUT' : 'POST', body: { ...form, margem_minima: nulo(form.margem_minima), vigencia_inicio: nulo(form.vigencia_inicio), vigencia_fim: nulo(form.vigencia_fim) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
    </Modal>}
    {alc && <Modal titulo="Alçada de desconto" onFechar={() => setAlc(null)} estreito>
      <div className="form">
        <label>Nível<input type="number" value={alc.nivel} onChange={e => setAlc({ ...alc, nivel: Number(e.target.value) })} /></label>
        <label className="span2">Descrição<input value={alc.descricao} onChange={e => setAlc({ ...alc, descricao: e.target.value })} /></label>
        <label>Aprova até %<input type="number" step="0.01" value={alc.ate_percentual} onChange={e => setAlc({ ...alc, ate_percentual: e.target.value })} /></label>
        <label>Aprovador (id do usuário)<input type="number" value={alc.aprovador_id ?? ''} onChange={e => setAlc({ ...alc, aprovador_id: e.target.value ? Number(e.target.value) : null })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(alc.id ? `${B}/alcadas-desconto/${alc.id}` : `${B}/alcadas-desconto`, { method: alc.id ? 'PUT' : 'POST', body: alc }), setErro, () => { setAlc(null); carregar() })}>Salvar</button></div>
    </Modal>}
  </>
}

// ---- Simulador de margem (ERP-0185) -------------------------------------------------------------------------------

export function SimuladorMargem() {
  const aux = useAux(['clientes', 'produtos', 'vendedores', 'canais', 'tabelas'])
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/simulacoes`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const cenario = { nome: '', produto_id: null, quantidade: 1, preco_unitario: '', desconto_percentual: 0, custo_unitario: '', aliquota_tributos: '', comissao_percentual: '', frete: 0 }
  const setC = (i: number, k: string, v: any) => setForm({ ...form, cenarios: form.cenarios.map((c: any, j: number) => j === i ? { ...c, [k]: v } : c) })
  const salvar = () => tentar(() => api<any>(form.id ? `${B}/simulacoes/${form.id}` : `${B}/simulacoes`, {
    method: form.id ? 'PUT' : 'POST', body: { ...form, uf_destino: nulo(form.uf_destino), cenarios: form.cenarios.map((c: any) => ({ ...c, preco_unitario: nulo(c.preco_unitario), custo_unitario: nulo(c.custo_unitario), aliquota_tributos: nulo(c.aliquota_tributos), comissao_percentual: nulo(c.comissao_percentual) })) },
  }).then(setDet), setErro, () => { setForm(null); carregar() })
  return <>
    <div className="topo"><h1>Simulador de margem</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ descricao: '', cliente_id: null, uf_destino: '', canal_id: null, tabela_preco_id: null, vendedor_id: null, observacao: '', cenarios: [{ ...cenario, nome: 'Cenário A' }] })}>Nova simulação</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Descrição</th><th className="num">Cenários</th><th className="num">Melhor margem</th><th>Escolhido</th></tr></thead>
      <tbody>{lista.map(x => <tr key={x.id} className="clicavel" onClick={() => setDet(x)}><td>{x.descricao}</td><td className="num">{x.cenarios.length}</td>
        <td className="num">{brl(Math.max(...x.cenarios.map((c: any) => c.margem_valor)))}</td><td>{x.cenarios.find((c: any) => c.id === x.cenario_escolhido_id)?.nome ?? '—'}</td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhuma simulação.</div>}</div>
    {form && <Modal titulo="Simulação de margem" onFechar={() => setForm(null)} largo>
      <h3>Contexto</h3>
      <div className="form">
        <label className="span2">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
        <label>Cliente<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={form.cliente_id} vazio="—" onChange={v => setForm({ ...form, cliente_id: v })} /></label>
        <label>UF destino<input maxLength={2} value={form.uf_destino ?? ''} onChange={e => setForm({ ...form, uf_destino: e.target.value })} /></label>
        <label>Vendedor (comissão)<Sel itens={aux('vendedores')} value={form.vendedor_id} vazio="—" onChange={v => setForm({ ...form, vendedor_id: v })} /></label>
        <label>Canal<Sel itens={aux('canais')} value={form.canal_id} vazio="—" onChange={v => setForm({ ...form, canal_id: v })} /></label>
        <label>Tabela de preço<Sel itens={aux('tabelas')} value={form.tabela_preco_id} vazio="Preço do produto" onChange={v => setForm({ ...form, tabela_preco_id: v })} /></label>
      </div>
      <h3>Cenários <span className="muted">tributos vazios = regra fiscal; custo vazio = custo do produto</span></h3>
      <div className="tabela"><table><thead><tr><th>Nome</th><th>Produto</th><th>Qtd</th><th>Preço</th><th>Desc. %</th><th>Custo</th><th>Tributos %</th><th>Comissão %</th><th>Frete</th><th></th></tr></thead>
        <tbody>{form.cenarios.map((c: any, i: number) => <tr key={i}>
          <td><input style={{ width: 90 }} value={c.nome} onChange={e => setC(i, 'nome', e.target.value)} /></td>
          <td><Sel itens={aux('produtos')} value={c.produto_id} vazio="…" onChange={v => setC(i, 'produto_id', v)} /></td>
          {['quantidade', 'preco_unitario', 'desconto_percentual', 'custo_unitario', 'aliquota_tributos', 'comissao_percentual', 'frete'].map(k =>
            <td key={k}><input type="number" step="0.01" style={{ width: 75 }} value={c[k]} onChange={e => setC(i, k, e.target.value)} /></td>)}
          <td><button className="pequeno" onClick={() => setForm({ ...form, cenarios: form.cenarios.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>)}</tbody></table></div>
      <div className="botoes"><button onClick={() => setForm({ ...form, cenarios: [...form.cenarios, { ...cenario, nome: `Cenário ${String.fromCharCode(65 + form.cenarios.length)}`, produto_id: form.cenarios[0]?.produto_id }] })}>Adicionar cenário</button>
        <button className="primario" onClick={salvar}>Calcular</button></div>
    </Modal>}
    {det && <Modal titulo={det.descricao} onFechar={() => setDet(null)} largo>
      <div className="tabela"><table><thead><tr><th>Cenário</th><th>Produto</th><th className="num">Receita</th><th className="num">Tributos</th><th className="num">Comissão</th><th className="num">Custo</th><th className="num">Frete</th><th className="num">Margem</th><th className="num">%</th><th>Política</th><th></th></tr></thead>
        <tbody>{det.cenarios.map((c: any) => <tr key={c.id} style={c.id === det.melhor_cenario_id ? { fontWeight: 600 } : undefined}>
          <td>{c.nome}{c.id === det.cenario_escolhido_id ? ' ✓' : ''}</td><td>{c.codigo} · {num(c.desconto_percentual)}%</td><td className="num">{brl(c.receita)}</td><td className="num">{brl(c.tributos)}</td><td className="num">{brl(c.comissao)}</td>
          <td className="num">{brl(c.custo_total)}</td><td className="num">{brl(c.frete)}</td><td className="num">{brl(c.margem_valor)}</td><td className="num">{num(c.margem_percentual, 1)}%</td>
          <td><Situacao s={c.situacao_desconto} />{c.avisos ? <div className="muted" style={{ fontSize: 11 }}>{c.avisos}</div> : null}</td>
          <td><button className="pequeno" onClick={() => tentar(() => api(`${B}/simulacoes/${det.id}/escolher/${c.id}`, { body: {} }).then(setDet), setErro, carregar)}>Escolher</button></td></tr>)}</tbody></table></div>
      <div className="botoes"><button onClick={() => setForm({ ...det, cenarios: det.cenarios.map((c: any) => ({ nome: c.nome, produto_id: c.produto_id, quantidade: c.quantidade, preco_unitario: c.preco_unitario, desconto_percentual: 0, custo_unitario: c.custo_unitario, aliquota_tributos: c.aliquota_tributos ?? '', comissao_percentual: c.comissao_percentual, frete: c.frete })) })}>Editar cenários</button>
        <button className="perigo" onClick={async () => (await confirmar('Excluir a simulação?')) && tentar(() => api(`${B}/simulacoes/${det.id}`, { method: 'DELETE' }), setErro, () => { setDet(null); carregar() })}>Excluir</button></div>
    </Modal>}
  </>
}

// ---- Metas de vendas (caderno) ---------------------------------------------------------------------------------------

export function Metas() {
  const aux = useAux(['vendedores', 'equipes'])
  const [competencia, setCompetencia] = useState(hoje().slice(0, 7))
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/metas?competencia=${competencia}`).then(setLista).catch(e => setErro(e.message)) }, [competencia])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Metas de vendas</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ competencia, vendedor_id: null, equipe_id: null, indicador: 'FATURAMENTO', valor_meta: 0, observacao: '' })}>Nova meta</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><input type="month" value={competencia} onChange={e => setCompetencia(e.target.value)} /></div>
    <div className="tabela"><table><thead><tr><th>Alvo</th><th>Indicador</th><th className="num">Meta</th><th className="num">Realizado</th><th className="num">Atingimento</th><th className="num">Projeção</th><th></th></tr></thead>
      <tbody>{lista.map(m => <tr key={m.id}><td>{m.alvo}</td><td>{m.indicador}</td>
        <td className="num">{['FATURAMENTO', 'MARGEM'].includes(m.indicador) ? brl(m.valor_meta) : num(m.valor_meta, 0)}</td>
        <td className="num">{['FATURAMENTO', 'MARGEM'].includes(m.indicador) ? brl(m.realizado) : num(m.realizado, 0)}</td>
        <td className="num">{num(m.atingimento, 1)}%</td><td className="num">{num(m.projecao_atingimento, 1)}%</td>
        <td className="acoes"><button className="pequeno" onClick={() => setForm({ ...m, observacao: m.observacao ?? '' })}>Editar</button>
          <button className="pequeno perigo" onClick={async () => (await confirmar('Excluir a meta?')) && tentar(() => api(`${B}/metas/${m.id}`, { method: 'DELETE' }), setErro, carregar)}>Excluir</button></td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhuma meta na competência.</div>}</div>
    {form && <Modal titulo="Meta" onFechar={() => setForm(null)} estreito>
      <div className="form">
        <label>Competência<input type="month" value={form.competencia} onChange={e => setForm({ ...form, competencia: e.target.value })} /></label>
        <label>Indicador<select value={form.indicador} onChange={e => setForm({ ...form, indicador: e.target.value })}>{['FATURAMENTO', 'MARGEM', 'PEDIDOS', 'NOVOS_CLIENTES'].map(x => <option key={x}>{x}</option>)}</select></label>
        <label>Vendedor<Sel itens={aux('vendedores')} value={form.vendedor_id} vazio="—" onChange={v => setForm({ ...form, vendedor_id: v, equipe_id: v ? null : form.equipe_id })} /></label>
        <label>ou Equipe<Sel itens={aux('equipes')} value={form.equipe_id} vazio="—" onChange={v => setForm({ ...form, equipe_id: v, vendedor_id: v ? null : form.vendedor_id })} /></label>
        <label>Valor da meta<input type="number" step="0.01" value={form.valor_meta} onChange={e => setForm({ ...form, valor_meta: e.target.value })} /></label>
        <label className="span2">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/metas/${form.id}` : `${B}/metas`, { method: form.id ? 'PUT' : 'POST', body: { competencia: form.competencia, vendedor_id: form.vendedor_id, equipe_id: form.equipe_id, indicador: form.indicador, valor_meta: form.valor_meta, observacao: nulo(form.observacao) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
    </Modal>}
  </>
}

// ---- Reservas com prazo (ERP-0189) -------------------------------------------------------------------------------------

export function Reservas() {
  const aux = useAux(['clientes', 'produtos', 'locais'])
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('ATIVA')
  const [form, setForm] = useState<any | null>(null)
  const [disp, setDisp] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/reservas${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message)) }, [estado])
  useEffect(carregar, [carregar])
  useEffect(() => {
    if (form?.produto_id && form?.local_id) api(`${B}/reservas/disponibilidade?produto_id=${form.produto_id}&local_id=${form.local_id}`).then(setDisp).catch(() => setDisp(null))
  }, [form?.produto_id, form?.local_id])
  return <>
    <div className="topo"><h1>Reserva e disponibilidade</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => { setDisp(null); setForm({ cliente_id: null, produto_id: null, local_id: null, quantidade: 1, validade: hoje(7), motivo: '' }) }}>Nova reserva</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todas</option>{['ATIVA', 'CONSUMIDA', 'EXPIRADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></div>
    <div className="tabela"><table><thead><tr><th>Nº</th><th>Cliente</th><th>Produto</th><th className="num">Qtd</th><th>Origem</th><th>Validade</th><th className="num">Dias</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(r => <tr key={r.id}><td>{r.numero}</td><td>{r.cliente}</td><td>{r.produto} {r.descricao}</td><td className="num">{num(r.quantidade)}</td><td>{r.origem}{r.origem_id ? ` ${r.origem_id}` : ''}</td>
        <td>{dataBR(r.validade)}</td><td className="num">{r.estado === 'ATIVA' ? r.dias_restantes : '—'}</td><td><Situacao s={r.estado} /></td>
        <td className="acoes">{r.estado === 'ATIVA' && <>
          <button className="pequeno" onClick={async () => { const v = await pedir('Nova validade (AAAA-MM-DD)'); const m = v && (await pedir('Motivo')); if (v && m) tentar(() => api(`${B}/reservas/${r.id}/prorrogar`, { body: { validade: v, motivo: m } }), setErro, carregar) }}>Prorrogar</button>
          <button className="pequeno" onClick={async () => { const n = await pedir('Id da nota que consumiu'); if (n) tentar(() => api(`${B}/reservas/${r.id}/consumir`, { body: { movimento_id: Number(n) } }), setErro, carregar) }}>Consumir</button>
          <button className="pequeno perigo" onClick={async () => { const m = await pedir('Motivo do cancelamento'); if (m) tentar(() => api(`${B}/reservas/${r.id}/cancelar`, { body: { motivo: m } }), setErro, carregar) }}>Cancelar</button></>}</td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhuma reserva.</div>}</div>
    {form && <Modal titulo="Nova reserva comercial" onFechar={() => setForm(null)}>
      <div className="form">
        <label className="span2">Cliente<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={form.cliente_id} vazio="Selecione…" onChange={v => setForm({ ...form, cliente_id: v })} /></label>
        <label className="span2">Produto<Sel itens={aux('produtos')} value={form.produto_id} vazio="Selecione…" onChange={v => setForm({ ...form, produto_id: v })} /></label>
        <label>Local<Sel itens={aux('locais')} value={form.local_id} vazio="Selecione…" onChange={v => setForm({ ...form, local_id: v })} /></label>
        <label>Quantidade<input type="number" value={form.quantidade} onChange={e => setForm({ ...form, quantidade: e.target.value })} /></label>
        <label>Validade (até 30 dias)<input type="date" value={form.validade} onChange={e => setForm({ ...form, validade: e.target.value })} /></label>
        <label className="span2">Motivo<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
      </div>
      {disp && <p className="muted">Saldo físico {num(disp.saldo_fisico)} · bloqueado no estoque {num(disp.bloqueado_estoque)} · reservado comercial {num(disp.reservado)} · <strong>disponível {num(disp.disponivel)}</strong>{disp.fonte === 'DISPONIVEL_A_PROMETER' ? ` · ATP ${num(disp.atp)}` : ''}</p>}
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/reservas`, { body: { ...form, motivo: nulo(form.motivo) } }), setErro, () => { setForm(null); carregar() })}>Reservar</button></div>
    </Modal>}
  </>
}

// ---- Separação de vendas (ERP-0190) -----------------------------------------------------------------------------------

export function SeparacaoVendas() {
  const [lista, setLista] = useState<any[]>([])
  const [pedidos, setPedidos] = useState<any[]>([])
  const [det, setDet] = useState<any | null>(null)
  const [qtd, setQtd] = useState<Record<number, any>>({})
  const [pessoa, setPessoa] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/separacoes`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/separacoes/pedidos`).then(setPedidos).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const abrir = (x: any) => { setDet(x); setPessoa(''); setQtd(Object.fromEntries(x.itens.map((i: any) => [i.id, { quantidade: x.estado === 'SEPARADA' ? i.quantidade_separada : i.quantidade_solicitada, divergencia: '' }]))) }
  const enviar = (caminho: string, extra: any) => tentar(() => api<any>(`${B}/separacoes/${det.id}/${caminho}`, { body: { ...extra, itens: Object.entries(qtd).map(([id, v]: any) => ({ item_id: Number(id), quantidade: v.quantidade, divergencia: nulo(v.divergencia) })) } }).then(abrir), setErro, carregar)
  return <>
    <div className="topo"><h1>Separação de vendas</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <h3>Pedidos aprovados aguardando separação</h3>
    <div className="tabela"><table><thead><tr><th>Pedido</th><th>Cliente</th><th>Emissão</th><th className="num">Valor</th><th></th></tr></thead>
      <tbody>{pedidos.map(p => <tr key={p.id}><td>{p.numero}</td><td>{p.cliente}</td><td>{dataBR(p.data_emissao)}</td><td className="num">{brl(p.valor_total)}</td>
        <td><button className="pequeno" onClick={() => tentar(async () => api<any>(`${B}/separacoes`, { body: { movimento_id: p.id, separador: nulo((await pedir('Separador')) || '') } }).then(abrir), setErro, carregar)}>Separar</button></td></tr>)}</tbody></table>
      {pedidos.length === 0 && <div className="vazio">Nenhum pedido pendente.</div>}</div>
    <h3>Separações</h3>
    <div className="tabela"><table><thead><tr><th>Nº</th><th>Pedido</th><th>Cliente</th><th>Separador</th><th>Conferente</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(x => <tr key={x.id} className="clicavel" onClick={() => abrir(x)}><td>{x.numero}</td><td>{x.pedido_numero}</td><td>{x.cliente}</td><td>{x.separador ?? '—'}</td><td>{x.conferente ?? '—'}</td><td><Situacao s={x.estado} /></td></tr>)}</tbody></table></div>
    {det && <Modal titulo={`Separação ${det.numero} — pedido ${det.pedido_numero}`} onFechar={() => setDet(null)} largo>
      <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Pedido</th><th className="num">Separado</th><th className="num">Conferido</th><th>Quantidade</th><th>Divergência</th></tr></thead>
        <tbody>{det.itens.map((i: any) => <tr key={i.id}><td>{i.codigo} {i.descricao}</td><td className="num">{num(i.quantidade_solicitada)}</td><td className="num">{num(i.quantidade_separada)}</td><td className="num">{num(i.quantidade_conferida)}</td>
          <td><input type="number" style={{ width: 90 }} disabled={!['ABERTA', 'EM_SEPARACAO', 'SEPARADA'].includes(det.estado)} value={qtd[i.id]?.quantidade ?? ''} onChange={e => setQtd({ ...qtd, [i.id]: { ...qtd[i.id], quantidade: e.target.value } })} /></td>
          <td><input value={qtd[i.id]?.divergencia ?? i.divergencia ?? ''} onChange={e => setQtd({ ...qtd, [i.id]: { ...qtd[i.id], divergencia: e.target.value } })} /></td></tr>)}</tbody></table></div>
      <div className="botoes">
        {['ABERTA', 'EM_SEPARACAO'].includes(det.estado) && <><input placeholder="Separador" value={pessoa} onChange={e => setPessoa(e.target.value)} /><button className="primario" onClick={() => enviar('apontar', { separador: nulo(pessoa) })}>Registrar separação</button></>}
        {det.estado === 'SEPARADA' && <><input placeholder="Conferente (outra pessoa)" value={pessoa} onChange={e => setPessoa(e.target.value)} /><button className="primario" onClick={() => enviar('conferir', { conferente: pessoa })}>Conferir</button></>}
        {det.estado === 'CONFERIDA' && <button className="primario" onClick={async () => (await confirmar('Faturar o conferido (emite a NF-e)?')) && tentar(() => api<any>(`${B}/separacoes/${det.id}/faturar`, { body: {} }).then(abrir), setErro, carregar)}>Faturar conferido</button>}
        {!['FATURADA', 'CANCELADA'].includes(det.estado) && <button className="perigo" onClick={async () => { const m = await pedir('Motivo do cancelamento'); if (m) tentar(() => api<any>(`${B}/separacoes/${det.id}/cancelar`, { body: { motivo: m } }).then(abrir), setErro, carregar) }}>Cancelar</button>}
      </div>
      {det.nota_id && <p>Nota gerada: id {det.nota_id}</p>}
    </Modal>}
  </>
}

// ---- Faturamento agrupado (ERP-0191) -----------------------------------------------------------------------------------

export function FaturamentoAgrupado() {
  const [grupos, setGrupos] = useState<any[]>([])
  const [historico, setHistorico] = useState<any[]>([])
  const [sel, setSel] = useState<number[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/faturamento/agrupaveis`).then(setGrupos).catch(e => setErro(e.message))
    api<any[]>(`${B}/faturamento`).then(setHistorico).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const alternar = (id: number) => setSel(sel.includes(id) ? sel.filter(x => x !== id) : [...sel, id])
  return <>
    <div className="topo"><h1>Faturamento agrupado</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button className="primario" disabled={sel.length < 2} onClick={async () => (await confirmar(`Faturar ${sel.length} pedidos numa única nota?`)) && tentar(() => api(`${B}/faturamento/agrupado`, { body: { pedidos: sel } }), setErro, () => { setSel([]); carregar() })}>Faturar selecionados ({sel.length})</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <p className="muted">Só formam uma nota pedidos do mesmo cliente, condição de pagamento, tipo, local e frete. Faturamento parcial de um pedido segue em Vendas.</p>
    {grupos.map((g, n) => <div key={n} className="card" style={{ marginBottom: 12 }}>
      <strong>{g.cliente}</strong> <span className="muted">· pendente {brl(g.valor_pendente)}{g.agrupavel ? '' : ' · pedido único'}</span>
      <div className="tabela"><table><thead><tr><th></th><th>Pedido</th><th>Emissão</th><th>Situação</th><th className="num">Valor</th></tr></thead>
        <tbody>{g.pedidos.map((p: any) => <tr key={p.id}><td><input type="checkbox" checked={sel.includes(p.id)} onChange={() => alternar(p.id)} /></td><td>{p.numero}</td><td>{dataBR(p.data_emissao)}</td><td><Situacao s={p.status} /></td><td className="num">{brl(p.valor_total)}</td></tr>)}</tbody></table></div>
    </div>)}
    {grupos.length === 0 && <div className="vazio">Nenhum pedido pendente de faturamento.</div>}
    <h3>Notas agrupadas emitidas</h3>
    <div className="tabela"><table><thead><tr><th>Nota</th><th>Cliente</th><th>Pedidos (ids)</th><th className="num">Valor</th><th>Situação</th></tr></thead>
      <tbody>{historico.map(f => <tr key={f.id}><td>{f.nota_numero}</td><td>{f.cliente}</td><td>{f.pedidos}</td><td className="num">{brl(f.valor_total)}</td><td><Situacao s={f.nota_status} /></td></tr>)}</tbody></table></div>
  </>
}

// ---- Expedição comercial: carga e romaneio (ERP-0192) ---------------------------------------------------------------

export function Expedicao() {
  const aux = useAux(['clientes'])
  const [lista, setLista] = useState<any[]>([])
  const [disponiveis, setDisponiveis] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [rom, setRom] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/cargas`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/cargas/notas-disponiveis`).then(setDisponiveis).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const transportadoras = aux('clientes').filter((p: any) => p.eh_fornecedor)
  const pesoTotal = form ? form.notas.reduce((s: number, n: any) => s + Number(n.peso || 0), 0) : 0
  return <>
    <div className="topo"><h1>Expedição comercial</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ data_prevista: hoje(), transportadora_id: null, veiculo: '', motorista: '', capacidade_kg: '', observacao: '', notas: [] })}>Montar carga</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Carga</th><th>Data</th><th>Veículo</th><th>Motorista</th><th className="num">Notas</th><th className="num">Volumes</th><th className="num">Peso (kg)</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(c => <tr key={c.id} className="clicavel" onClick={() => setDet(c)}><td>{c.numero}</td><td>{dataBR(c.data_prevista)}</td><td>{c.veiculo ?? '—'}</td><td>{c.motorista ?? '—'}</td><td className="num">{c.notas.length}</td><td className="num">{c.volumes_total}</td><td className="num">{num(c.peso_total, 1)}</td><td><Situacao s={c.estado} /></td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhuma carga.</div>}</div>
    {form && <Modal titulo={form.id ? `Carga ${form.numero}` : 'Montar carga'} onFechar={() => setForm(null)} largo>
      <h3>Identificação e operação</h3>
      <div className="form">
        <label>Data prevista<input type="date" value={form.data_prevista} onChange={e => setForm({ ...form, data_prevista: e.target.value })} /></label>
        <label>Transportadora<Sel itens={transportadoras} value={form.transportadora_id} vazio="Frota própria" onChange={v => setForm({ ...form, transportadora_id: v })} /></label>
        <label>Placa<input value={form.veiculo ?? ''} onChange={e => setForm({ ...form, veiculo: e.target.value })} /></label>
        <label>Motorista<input value={form.motorista ?? ''} onChange={e => setForm({ ...form, motorista: e.target.value })} /></label>
        <label>Capacidade (kg)<input type="number" value={form.capacidade_kg ?? ''} onChange={e => setForm({ ...form, capacidade_kg: e.target.value })} /></label>
      </div>
      <h3>Volumes <span className="muted">peso {num(pesoTotal, 1)} kg</span></h3>
      <div className="tabela"><table><thead><tr><th></th><th>Nota</th><th>Cliente</th><th className="num">Valor</th><th>Volumes</th><th>Peso (kg)</th></tr></thead>
        <tbody>{[...form.notas.map((n: any) => ({ ...disponiveis.find(d => d.id === n.nota_id), ...n, id: n.nota_id })), ...disponiveis.filter(d => !form.notas.some((n: any) => n.nota_id === d.id))].map((d: any) => {
          const linha = form.notas.find((n: any) => n.nota_id === d.id)
          const setN = (k: string, v: any) => setForm({ ...form, notas: form.notas.map((n: any) => n.nota_id === d.id ? { ...n, [k]: v } : n) })
          return <tr key={d.id}><td><input type="checkbox" checked={!!linha} onChange={() => setForm({ ...form, notas: linha ? form.notas.filter((n: any) => n.nota_id !== d.id) : [...form.notas, { nota_id: d.id, volumes: 1, peso: d.peso }] })} /></td>
            <td>{d.numero}</td><td>{d.cliente}</td><td className="num">{brl(d.valor_total)}</td>
            <td>{linha && <input type="number" style={{ width: 70 }} value={linha.volumes} onChange={e => setN('volumes', Number(e.target.value))} />}</td>
            <td>{linha && <input type="number" style={{ width: 90 }} value={linha.peso ?? ''} onChange={e => setN('peso', e.target.value)} />}</td></tr>
        })}</tbody></table></div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/cargas/${form.id}` : `${B}/cargas`, { method: form.id ? 'PUT' : 'POST', body: { ...form, capacidade_kg: nulo(form.capacidade_kg), veiculo: nulo(form.veiculo), motorista: nulo(form.motorista), observacao: nulo(form.observacao), notas: form.notas.map((n: any) => ({ nota_id: n.nota_id, volumes: n.volumes, peso: nulo(n.peso) })) } }), setErro, () => { setForm(null); carregar() })}>Salvar carga</button></div>
    </Modal>}
    {det && <Modal titulo={`Carga ${det.numero}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Situação" valor={det.estado} /><Kpi rotulo="Peso" valor={`${num(det.peso_total, 1)} kg`} alerta={det.capacidade_kg && det.peso_total > det.capacidade_kg} /><Kpi rotulo="Volumes" valor={det.volumes_total} /></div>
      <div className="tabela"><table><thead><tr><th>#</th><th>Nota</th><th>Cliente</th><th className="num">Volumes</th><th className="num">Conferidos</th><th>Entrega</th><th></th></tr></thead>
        <tbody>{det.notas.map((n: any) => <tr key={n.id}><td>{n.ordem}</td><td>{n.numero}</td><td>{n.cliente}</td><td className="num">{n.volumes}</td><td className="num">{n.volumes_conferidos}</td><td>{n.entregue_em ? `${dataBR(n.entregue_em)} — ${n.recebedor}` : '—'}</td>
          <td>{det.estado === 'EXPEDIDA' && !n.entregue_em && <button className="pequeno" onClick={async () => { const r = await pedir('Quem recebeu'); if (r) tentar(() => api<any>(`${B}/cargas/${det.id}/entregar`, { body: { nota_id: n.nota_id, recebedor: r } }).then(setDet), setErro, carregar) }}>Registrar entrega</button>}</td></tr>)}</tbody></table></div>
      <div className="botoes">
        <button onClick={() => api(`${B}/cargas/${det.id}/romaneio`).then(setRom).catch(e => setErro(e.message))}>Romaneio</button>
        {det.estado === 'MONTAGEM' && <><button onClick={() => { setForm({ ...det, capacidade_kg: det.capacidade_kg ?? '', notas: det.notas.map((n: any) => ({ nota_id: n.nota_id, volumes: n.volumes, peso: n.peso, numero: n.numero, cliente: n.cliente })) }); setDet(null) }}>Editar</button>
          <button className="primario" onClick={async () => {
            const lacre = await pedir('Lacre (opcional)')
            const conferencias: { nota_id: number; volumes_conferidos: number }[] = []
            for (const n of det.notas) conferencias.push({ nota_id: n.nota_id, volumes_conferidos: Number((await pedir(`Volumes conferidos da nota ${n.numero} (de ${n.volumes})`)) || 0) })
            tentar(() => api<any>(`${B}/cargas/${det.id}/expedir`, { body: { lacre: nulo(lacre), conferencias } }).then(setDet), setErro, carregar)
          }}>Conferir e expedir</button>
          <button className="perigo" onClick={async () => { const m = await pedir('Motivo do cancelamento'); if (m) tentar(() => api<any>(`${B}/cargas/${det.id}/cancelar`, { body: { motivo: m } }).then(setDet), setErro, carregar) }}>Cancelar</button></>}
      </div>
    </Modal>}
    {rom && <Modal titulo={`Romaneio da carga ${rom.carga}`} onFechar={() => setRom(null)} largo>
      <p>{dataBR(rom.data_prevista)} · veículo {rom.veiculo ?? '—'} · motorista {rom.motorista ?? '—'} · lacre {rom.lacre ?? '—'} · {num(rom.peso_total, 1)} kg · {rom.volumes_total} volumes</p>
      {rom.notas.map((n: any) => <div key={n.nota_id} className="card" style={{ marginBottom: 8 }}><strong>{n.ordem}. NF {n.numero}</strong> — {n.cliente} <span className="muted">{n.destino}</span>
        <div className="muted">{n.volumes} vol. · {num(n.peso, 1)} kg · {brl(n.valor)} · {n.itens.map((i: any) => `${num(i.quantidade, 0)} ${i.produto}`).join(', ')}</div></div>)}
      <div className="botoes"><button onClick={() => window.print()}>Imprimir</button></div>
    </Modal>}
  </>
}

// ---- Devoluções e trocas (ERP-0193) -----------------------------------------------------------------------------------

export function Trocas() {
  const aux = useAux(['produtos'])
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [nota, setNota] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/trocas`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const buscarNota = (id: string) => api(`${B}/trocas/nota/${id}`).then((n: any) => { setNota(n); setForm({ nota_origem_id: n.id, motivo: '', observacao: '', itens: [] }) }).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api<any>(`${B}/trocas/${det.id}/${caminho}`, { body: body ?? {} }).then(setDet), setErro, carregar)
  return <>
    <div className="topo"><h1>Devoluções e trocas</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={async () => { const id = await pedir('Id da nota de venda'); if (id) buscarNota(id) }}>Nova troca</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <p className="muted">A troca devolve os itens da nota de origem (crédito ao cliente pelo financeiro) e fatura a nova entrega. Devolução simples segue em Vendas.</p>
    <div className="tabela"><table><thead><tr><th>Nº</th><th>Nota origem</th><th>Cliente</th><th>Motivo</th><th className="num">Devolvido</th><th className="num">Novo</th><th className="num">Diferença</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(t => <tr key={t.id} className="clicavel" onClick={() => setDet(t)}><td>{t.numero}</td><td>{t.nota_origem_numero}</td><td>{t.cliente}</td><td>{t.motivo}</td><td className="num">{brl(t.valor_devolvido)}</td><td className="num">{brl(t.valor_novo)}</td><td className="num">{brl(t.diferenca)}</td><td><Situacao s={t.estado} /></td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhuma troca.</div>}</div>
    {form && nota && <Modal titulo={`Troca da nota ${nota.numero} — ${nota.cliente}`} onFechar={() => setForm(null)} largo>
      <p className="muted">Prazo de troca até {dataBR(nota.prazo_troca)}.</p>
      <div className="form"><label className="span4">Motivo<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label></div>
      <div className="tabela"><table><thead><tr><th>Item devolvido</th><th className="num">Saldo</th><th>Qtd devolver</th><th>Produto novo</th><th>Qtd nova</th><th>Preço novo</th><th></th></tr></thead>
        <tbody>{form.itens.map((it: any, i: number) => {
          const set = (k: string, v: any) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
          return <tr key={i}><td><select value={it.item_origem_id} onChange={e => set('item_origem_id', Number(e.target.value))}>{nota.itens.map((n: any) => <option key={n.id} value={n.id}>{n.codigo} {n.descricao}</option>)}</select></td>
            <td className="num">{num(nota.itens.find((n: any) => n.id === it.item_origem_id)?.saldo)}</td>
            <td><input type="number" style={{ width: 80 }} value={it.quantidade} onChange={e => set('quantidade', e.target.value)} /></td>
            <td><Sel itens={aux('produtos')} value={it.produto_novo_id} vazio="…" onChange={v => set('produto_novo_id', v)} /></td>
            <td><input type="number" style={{ width: 80 }} value={it.quantidade_nova} onChange={e => set('quantidade_nova', e.target.value)} /></td>
            <td><input type="number" step="0.01" style={{ width: 90 }} value={it.preco_novo ?? ''} onChange={e => set('preco_novo', e.target.value)} /></td>
            <td><button className="pequeno" onClick={() => setForm({ ...form, itens: form.itens.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
        })}</tbody></table></div>
      <div className="botoes"><button onClick={() => setForm({ ...form, itens: [...form.itens, { item_origem_id: nota.itens[0]?.id, quantidade: 1, produto_novo_id: nota.itens[0]?.produto_id, quantidade_nova: 1, preco_novo: '' }] })}>Adicionar item</button>
        <button className="primario" onClick={() => tentar(() => api(`${B}/trocas`, { body: { ...form, observacao: nulo(form.observacao), itens: form.itens.map((i: any) => ({ ...i, preco_novo: nulo(i.preco_novo) })) } }), setErro, () => { setForm(null); carregar() })}>Abrir troca</button></div>
    </Modal>}
    {det && <Modal titulo={`Troca ${det.numero}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Situação" valor={det.estado} /><Kpi rotulo="Devolvido" valor={brl(det.valor_devolvido)} /><Kpi rotulo="Nova entrega" valor={brl(det.valor_novo)} /><Kpi rotulo="Diferença" valor={brl(det.diferenca)} /></div>
      <div className="tabela"><table><thead><tr><th>Devolve</th><th className="num">Qtd</th><th>Entrega</th><th className="num">Qtd</th><th className="num">Preço</th></tr></thead>
        <tbody>{det.itens.map((i: any) => <tr key={i.id}><td>{i.produto}</td><td className="num">{num(i.quantidade)}</td><td>{i.produto_novo}</td><td className="num">{num(i.quantidade_nova)}</td><td className="num">{brl(i.preco_novo)}</td></tr>)}</tbody></table></div>
      {det.devolucao_numero && <p>Devolução {det.devolucao_numero} · pedido {det.pedido_numero} · nova nota {det.nota_nova_numero}</p>}
      <div className="botoes">
        {det.estado === 'ABERTA' && <button className="primario" onClick={() => acao('aprovar')}>Aprovar</button>}
        {det.estado === 'APROVADA' && <button className="primario" onClick={async () => (await confirmar('Emitir a devolução e a nova nota?')) && acao('executar')}>Executar troca</button>}
        {['ABERTA', 'APROVADA'].includes(det.estado) && <button className="perigo" onClick={async () => { const m = await pedir('Motivo do cancelamento'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
      </div>
    </Modal>}
  </>
}

// ---- Contratos comerciais: reajuste e renovação (ERP-0195) ----------------------------------------------------------

export function ContratosComerciais() {
  const aux = useAux(['clientes'])
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/contratos`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const acao = (caminho: string, body: any) => tentar(() => api<any>(`${B}/contratos/${det.id}/${caminho}`, { body }).then(setDet), setErro, carregar)
  return <>
    <div className="topo"><h1>Contratos comerciais</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button onClick={() => tentar(() => api<any>(`${B}/contratos/renovar-automaticos`, { body: {} }).then(async r => await avisar(`${r.renovados} contrato(s) renovado(s)`)), setErro, carregar)}>Renovar automáticos vencidos</button>
      <button className="primario" onClick={() => setForm({ cliente_id: null, formalizacao_id: null, objeto: '', valor_mensal: 0, inicio: hoje(), fim: hoje(365), indice: 'IPCA', percentual_fixo: '', periodicidade_meses: 12, renovacao_automatica: false, prazo_renovacao_meses: 12, aviso_previo_dias: 30 })}>Novo contrato</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <p className="muted">Contrato, assinatura, aditivo e distrato das vendas IJP seguem na formalização; aqui, os contratos com valor mensal, reajuste por índice e renovação.</p>
    <div className="tabela"><table><thead><tr><th>Nº / versão</th><th>Cliente</th><th>Objeto</th><th>Vigência</th><th className="num">Mensal</th><th>Índice</th><th>Próx. reajuste</th><th>Situação</th></tr></thead>
      <tbody>{lista.map(c => <tr key={c.id} className="clicavel" onClick={() => setDet(c)}><td>{c.numero} v{c.versao}</td><td>{c.cliente}</td><td>{c.objeto}</td><td>{dataBR(c.inicio)} a {dataBR(c.fim)}</td><td className="num">{brl(c.valor_mensal)}</td><td>{c.indice}</td><td>{dataBR(c.proximo_reajuste) || '—'}</td><td><Situacao s={c.estado} /></td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhum contrato.</div>}</div>
    {form && <Modal titulo={form.id ? `Contrato ${form.numero}` : 'Novo contrato'} onFechar={() => setForm(null)}>
      <div className="form">
        <label className="span2">Cliente<Sel itens={aux('clientes').filter(c => c.eh_cliente)} value={form.cliente_id} vazio="Selecione…" onChange={v => setForm({ ...form, cliente_id: v })} /></label>
        <label className="span2">Objeto<input value={form.objeto} onChange={e => setForm({ ...form, objeto: e.target.value })} /></label>
        <label>Valor mensal<input type="number" step="0.01" value={form.valor_mensal} onChange={e => setForm({ ...form, valor_mensal: e.target.value })} /></label>
        <label>Início<input type="date" value={form.inicio} onChange={e => setForm({ ...form, inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={form.fim} onChange={e => setForm({ ...form, fim: e.target.value })} /></label>
        <label>Índice<select value={form.indice} onChange={e => setForm({ ...form, indice: e.target.value })}>{['IPCA', 'IGPM', 'INPC', 'FIXO', 'NENHUM'].map(x => <option key={x}>{x}</option>)}</select></label>
        {form.indice === 'FIXO' && <label>Percentual fixo<input type="number" step="0.01" value={form.percentual_fixo} onChange={e => setForm({ ...form, percentual_fixo: e.target.value })} /></label>}
        <label>Periodicidade (meses)<input type="number" value={form.periodicidade_meses} onChange={e => setForm({ ...form, periodicidade_meses: Number(e.target.value) })} /></label>
        <label>Renovação (meses)<input type="number" value={form.prazo_renovacao_meses} onChange={e => setForm({ ...form, prazo_renovacao_meses: Number(e.target.value) })} /></label>
        <label>Aviso prévio (dias)<input type="number" value={form.aviso_previo_dias} onChange={e => setForm({ ...form, aviso_previo_dias: Number(e.target.value) })} /></label>
        <label className="check"><input type="checkbox" checked={form.renovacao_automatica} onChange={e => setForm({ ...form, renovacao_automatica: e.target.checked })} />Renovação automática</label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/contratos/${form.id}` : `${B}/contratos`, { method: form.id ? 'PUT' : 'POST', body: { ...form, percentual_fixo: nulo(form.percentual_fixo) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
    </Modal>}
    {det && <Modal titulo={`Contrato ${det.numero} v${det.versao} — ${det.cliente}`} onFechar={() => setDet(null)} largo>
      <div className="cards"><Kpi rotulo="Situação" valor={det.estado} /><Kpi rotulo="Valor mensal" valor={brl(det.valor_mensal)} /><Kpi rotulo="Próximo reajuste" valor={dataBR(det.proximo_reajuste) || '—'} /><Kpi rotulo="Renovação a partir de" valor={dataBR(det.janela_renovacao)} /></div>
      {det.estado === 'VIGENTE' && <div className="botoes">
        <button onClick={() => setForm({ ...det, percentual_fixo: det.percentual_fixo ?? '' })}>Editar</button>
        <button className="primario" onClick={async () => (await confirmar('Aplicar o reajuste pelo índice do contrato?')) && acao('reajustar', {})}>Reajustar</button>
        <button onClick={async () => { const p = await pedir('Percentual manual'); const j = p && (await pedir('Justificativa')); if (p && j) acao('reajustar', { percentual: Number(p), justificativa: j }) }}>Reajuste manual</button>
        <button onClick={async () => (await confirmar('Renovar o contrato (nova versão)?')) && acao('renovar', {})}>Renovar</button>
        <button className="perigo" onClick={async () => { const m = await pedir('Motivo do encerramento'); if (m) acao('encerrar', { motivo: m }) }}>Encerrar</button></div>}
      <h3>Reajustes</h3>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Índice</th><th>Período</th><th className="num">%</th><th className="num">De</th><th className="num">Para</th></tr></thead>
        <tbody>{det.reajustes.map((r: any) => <tr key={r.id}><td>{dataBR(r.data)}</td><td>{r.indice}</td><td>{r.periodo ?? '—'}</td><td className="num">{num(r.percentual, 4)}</td><td className="num">{brl(r.valor_anterior)}</td><td className="num">{brl(r.valor_novo)}</td></tr>)}</tbody></table></div>
      <p>Versões: {det.versoes.map((v: any) => `v${v.versao} ${dataBR(v.inicio)}–${dataBR(v.fim)} (${v.estado})`).join(' · ')}</p>
    </Modal>}
  </>
}

// ---- Pós-venda e garantia por item (ERP-0196) -------------------------------------------------------------------------

export function GarantiasItem() {
  const aux = useAux(['produtos', 'grupos'])
  const [lista, setLista] = useState<any[]>([])
  const [politicas, setPoliticas] = useState<any[]>([])
  const [situacao, setSituacao] = useState('')
  const [pol, setPol] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/garantias${situacao ? `?situacao=${situacao}` : ''}`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/politicas-garantia`).then(setPoliticas).catch(() => undefined)
  }, [situacao])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Pós-venda e garantia</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button onClick={() => setPol({ produto_id: null, grupo_estoque_id: null, prazo_dias: 365, base: 'EMISSAO', cobertura: '', exclusoes: '', ativo: true })}>Nova política</button>
      <button className="primario" onClick={async () => { const n = await pedir('Id da nota de venda'); if (n) tentar(() => api<any>(`${B}/garantias/gerar`, { body: { nota_id: Number(n) } }).then(async r => r.pendentes?.length && (await avisar(r.pendentes.join('\n')))), setErro, carregar) }}>Gerar garantias da nota</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <p className="muted">Uma garantia por item vendido, pelo prazo da política do produto ou do grupo (sem política: garantia legal de 90 dias). Assistência técnica segue em Serviços → Chamados.</p>
    <div className="filtros"><select value={situacao} onChange={e => setSituacao(e.target.value)}><option value="">Todas</option>{['VIGENTE', 'EXPIRADA', 'FUTURA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></div>
    <div className="tabela"><table><thead><tr><th>Nota</th><th>Cliente</th><th>Produto</th><th className="num">Qtd</th><th>Vigência</th><th>Cobertura</th><th>Ocorrências</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(g => <tr key={g.id}><td>{g.nota_numero}</td><td>{g.cliente}</td><td>{g.produto} {g.descricao}</td><td className="num">{num(g.quantidade)}</td><td>{dataBR(g.data_inicio)} a {dataBR(g.data_fim)}</td><td>{g.cobertura}</td>
        <td>{g.ocorrencias.map((o: any) => `${dataBR(o.data)} ${o.problema} (${o.decisao})`).join('; ') || '—'}</td><td><Situacao s={g.situacao} /></td>
        <td><button className="pequeno" onClick={async () => { const p = await pedir('Problema relatado'); if (p) tentar(() => api(`${B}/garantias/${g.id}/acionar`, { body: { problema: p } }), setErro, carregar) }}>Acionar</button></td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhuma garantia.</div>}</div>
    <h3>Políticas de garantia</h3>
    <div className="tabela"><table><thead><tr><th>Produto / grupo</th><th className="num">Prazo (dias)</th><th>Conta a partir de</th><th>Cobertura</th><th></th></tr></thead>
      <tbody>{politicas.map(p => <tr key={p.id}><td>{p.produto ?? `grupo ${p.grupo_estoque_id}`}</td><td className="num">{p.prazo_dias}</td><td>{p.base}</td><td>{p.cobertura}</td><td><button className="pequeno" onClick={() => setPol({ ...p, exclusoes: p.exclusoes ?? '' })}>Editar</button></td></tr>)}</tbody></table></div>
    {pol && <Modal titulo="Política de garantia" onFechar={() => setPol(null)}>
      <div className="form">
        <label>Produto<Sel itens={aux('produtos')} value={pol.produto_id} vazio="—" onChange={v => setPol({ ...pol, produto_id: v, grupo_estoque_id: v ? null : pol.grupo_estoque_id })} /></label>
        <label>ou Grupo<Sel itens={aux('grupos')} value={pol.grupo_estoque_id} vazio="—" onChange={v => setPol({ ...pol, grupo_estoque_id: v, produto_id: v ? null : pol.produto_id })} /></label>
        <label>Prazo (dias)<input type="number" value={pol.prazo_dias} onChange={e => setPol({ ...pol, prazo_dias: Number(e.target.value) })} /></label>
        <label>Conta a partir da<select value={pol.base} onChange={e => setPol({ ...pol, base: e.target.value })}><option value="EMISSAO">Emissão da nota</option><option value="ENTREGA">Entrega</option></select></label>
        <label className="span4">Cobertura<textarea value={pol.cobertura} onChange={e => setPol({ ...pol, cobertura: e.target.value })} /></label>
        <label className="span4">Exclusões<textarea value={pol.exclusoes} onChange={e => setPol({ ...pol, exclusoes: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(pol.id ? `${B}/politicas-garantia/${pol.id}` : `${B}/politicas-garantia`, { method: pol.id ? 'PUT' : 'POST', body: { ...pol, exclusoes: nulo(pol.exclusoes) } }), setErro, () => { setPol(null); carregar() })}>Salvar</button></div>
    </Modal>}
  </>
}

// ---- Extrato e pagamento de comissões (caderno) ------------------------------------------------------------------------

export function ComissoesExtrato() {
  const aux = useAux(['clientes', 'vendedores'])
  const [competencia, setCompetencia] = useState(hoje().slice(0, 7))
  const [extrato, setExtrato] = useState<any[]>([])
  const [pagamentos, setPagamentos] = useState<any[]>([])
  const [pagar, setPagar] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/comissoes/extrato?competencia=${competencia}`).then(setExtrato).catch(e => setErro(e.message))
    api<any[]>(`${B}/comissoes/pagamentos`).then(setPagamentos).catch(() => undefined)
  }, [competencia])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Extrato de comissões</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button className="primario" onClick={() => tentar(() => api<any>(`${B}/comissoes/apurar`, { body: { competencia } }).then(async r => await avisar(`${r.lancamentos_criados} lançamento(s) novo(s), ${r.estornados} estornado(s)`)), setErro, carregar)}>Apurar competência</button>
      <button onClick={async () => { const v = await pedir('Id do vendedor'); const valor = v && (await pedir('Valor do ajuste (negativo para desconto)')); const m = valor && (await pedir('Motivo')); if (v && valor && m) tentar(() => api(`${B}/comissoes/ajustes`, { body: { competencia, vendedor_id: Number(v), valor: Number(valor), motivo: m } }), setErro, carregar) }}>Ajuste manual</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><input type="month" value={competencia} onChange={e => setCompetencia(e.target.value)} /></div>
    {extrato.map(b => <div key={`${b.beneficiario_tipo}${b.beneficiario_id}`} className="card" style={{ marginBottom: 12 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}><strong>{b.beneficiario} <span className="muted">({b.beneficiario_tipo.toLowerCase()})</span></strong>
        <span>A pagar {brl(b.a_pagar)} · pago {brl(b.pago)} · estornado {brl(b.estornado)}</span>
        {b.a_pagar > 0 && <button className="pequeno primario" onClick={() => setPagar({ lancamentos: b.lancamentos.filter((l: any) => l.estado === 'A_PAGAR').map((l: any) => l.id), favorecido_id: null, vencimento: hoje(10), total: b.a_pagar, nome: b.beneficiario })}>Pagar saldo</button>}</div>
      <div className="tabela"><table><thead><tr><th>Competência</th><th>Origem</th><th>Documento</th><th className="num">Base</th><th className="num">%</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{b.lancamentos.map((l: any) => <tr key={l.id}><td>{l.competencia}</td><td>{l.origem}</td><td>{l.documento}</td><td className="num">{brl(l.base)}</td><td className="num">{num(l.percentual)}</td><td className="num">{brl(l.valor)}</td><td><Situacao s={l.estado} /></td></tr>)}</tbody></table></div>
    </div>)}
    {extrato.length === 0 && <div className="vazio">Nenhum lançamento na competência: apure para trazer vendas, devoluções e formalizações.</div>}
    <h3>Pagamentos</h3>
    <div className="tabela"><table><thead><tr><th>Nº</th><th>Beneficiário</th><th>Favorecido</th><th>Vencimento</th><th className="num">Valor</th><th>Título</th><th>Situação</th><th></th></tr></thead>
      <tbody>{pagamentos.map(p => <tr key={p.id}><td>{p.numero}</td><td>{p.beneficiario_nome}</td><td>{p.favorecido}</td><td>{dataBR(p.vencimento)}</td><td className="num">{brl(p.valor_total)}</td>
        <td>{p.titulos.map((t: any) => `COM ${t.numero} (${t.status})`).join(', ')}</td><td><Situacao s={p.estado} /></td>
        <td>{p.estado === 'GERADO' && <button className="pequeno perigo" onClick={async () => { const m = await pedir('Motivo do cancelamento'); if (m) tentar(() => api(`${B}/comissoes/pagamentos/${p.id}/cancelar`, { body: { motivo: m } }), setErro, carregar) }}>Cancelar</button>}</td></tr>)}</tbody></table></div>
    {pagar && <Modal titulo={`Pagar comissão — ${pagar.nome}`} onFechar={() => setPagar(null)} estreito>
      <p>{pagar.lancamentos.length} lançamento(s) · total {brl(pagar.total)}</p>
      <div className="form">
        <label className="span2">Favorecido (cadastro de fornecedor)<Sel itens={aux('clientes').filter((p: any) => p.eh_fornecedor)} value={pagar.favorecido_id} vazio="Selecione…" onChange={v => setPagar({ ...pagar, favorecido_id: v })} /></label>
        <label>Vencimento<input type="date" value={pagar.vencimento} onChange={e => setPagar({ ...pagar, vencimento: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/comissoes/pagamentos`, { body: { lancamentos: pagar.lancamentos, favorecido_id: pagar.favorecido_id, vencimento: pagar.vencimento } }), setErro, () => { setPagar(null); carregar() })}>Gerar título a pagar</button></div>
    </Modal>}
  </>
}

// ---- Catálogo B2B (caderno) ---------------------------------------------------------------------------------------------

export function CatalogoB2B() {
  const aux = useAux(['clientes', 'produtos', 'canais', 'tabelas', 'condicoes'])
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [vit, setVit] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`${B}/catalogos`).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const novo = { codigo: '', nome: '', canal_id: null, tabela_preco_id: null, condicao_pagamento_id: null, vigencia_inicio: '', vigencia_fim: '', pedido_minimo: 0, itens: [], clientes: [] }
  const setI = (i: number, k: string, v: any) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
  const abrirVitrine = (c: any) => { const cli = c.clientes[0]?.cliente_id; if (!cli) { setErro('Habilite um cliente no catálogo'); return }
    api(`${B}/catalogos/${c.id}/vitrine?cliente_id=${cli}`).then((v: any) => setVit({ ...v, id: c.id, cliente_id: cli, clientes: c.clientes, qtd: {} })).catch(e => setErro(e.message)) }
  return <>
    <div className="topo"><h1>Catálogo B2B</h1><div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm(novo)}>Novo catálogo</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Código</th><th>Nome</th><th className="num">Itens</th><th className="num">Clientes</th><th className="num">Pedido mínimo</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(c => <tr key={c.id}><td>{c.codigo}</td><td>{c.nome}</td><td className="num">{c.itens.length}</td><td className="num">{c.clientes.length}</td><td className="num">{brl(c.pedido_minimo)}</td><td><Situacao s={c.estado} /></td>
        <td className="acoes">{c.estado !== 'ENCERRADO' && <button className="pequeno" onClick={() => setForm({ ...c, vigencia_inicio: c.vigencia_inicio ?? '', vigencia_fim: c.vigencia_fim ?? '', clientes: c.clientes.map((x: any) => x.cliente_id), itens: c.itens.map((i: any) => ({ produto_id: i.produto_id, preco: i.preco ?? '', quantidade_minima: i.quantidade_minima, multiplo: i.multiplo, destaque: i.destaque, ativo: i.ativo })) })}>Editar</button>}
          {c.estado === 'RASCUNHO' && <button className="pequeno primario" onClick={() => tentar(() => api(`${B}/catalogos/${c.id}/publicar`, { body: {} }), setErro, carregar)}>Publicar</button>}
          {c.estado === 'PUBLICADO' && <><button className="pequeno" onClick={() => abrirVitrine(c)}>Vitrine e pedido</button>
            <button className="pequeno perigo" onClick={async () => (await confirmar('Encerrar o catálogo?')) && tentar(() => api(`${B}/catalogos/${c.id}/encerrar`, { body: {} }), setErro, carregar)}>Encerrar</button></>}</td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhum catálogo.</div>}</div>
    {form && <Modal titulo={form.id ? `Catálogo ${form.codigo}` : 'Novo catálogo'} onFechar={() => setForm(null)} largo>
      <div className="form">
        <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
        <label className="span2">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label>Canal<Sel itens={aux('canais')} value={form.canal_id} vazio="—" onChange={v => setForm({ ...form, canal_id: v })} /></label>
        <label>Tabela de preço<Sel itens={aux('tabelas')} value={form.tabela_preco_id} vazio="Preço do produto" onChange={v => setForm({ ...form, tabela_preco_id: v })} /></label>
        <label>Condição de pagamento<Sel itens={aux('condicoes')} value={form.condicao_pagamento_id} vazio="Selecione…" onChange={v => setForm({ ...form, condicao_pagamento_id: v })} /></label>
        <label>Pedido mínimo<input type="number" step="0.01" value={form.pedido_minimo} onChange={e => setForm({ ...form, pedido_minimo: e.target.value })} /></label>
        <label>Início<input type="date" value={form.vigencia_inicio} onChange={e => setForm({ ...form, vigencia_inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={form.vigencia_fim} onChange={e => setForm({ ...form, vigencia_fim: e.target.value })} /></label>
      </div>
      <h3>Clientes habilitados</h3>
      <div className="filtros" style={{ flexWrap: 'wrap' }}>{aux('clientes').filter(c => c.eh_cliente).map(c => <label key={c.id} className="check"><input type="checkbox" checked={form.clientes.includes(c.id)} onChange={() => setForm({ ...form, clientes: form.clientes.includes(c.id) ? form.clientes.filter((x: number) => x !== c.id) : [...form.clientes, c.id] })} />{c.nome}</label>)}</div>
      <h3>Itens</h3>
      <div className="tabela"><table><thead><tr><th>Produto</th><th>Preço (vazio = tabela)</th><th>Qtd mínima</th><th>Múltiplo</th><th>Destaque</th><th>Ativo</th><th></th></tr></thead>
        <tbody>{form.itens.map((it: any, i: number) => <tr key={i}><td><Sel itens={aux('produtos')} value={it.produto_id} vazio="…" onChange={v => setI(i, 'produto_id', v)} /></td>
          <td><input type="number" step="0.01" style={{ width: 90 }} value={it.preco} onChange={e => setI(i, 'preco', e.target.value)} /></td>
          <td><input type="number" style={{ width: 70 }} value={it.quantidade_minima} onChange={e => setI(i, 'quantidade_minima', e.target.value)} /></td>
          <td><input type="number" style={{ width: 70 }} value={it.multiplo} onChange={e => setI(i, 'multiplo', e.target.value)} /></td>
          <td><input type="checkbox" checked={it.destaque} onChange={e => setI(i, 'destaque', e.target.checked)} /></td>
          <td><input type="checkbox" checked={it.ativo} onChange={e => setI(i, 'ativo', e.target.checked)} /></td>
          <td><button className="pequeno" onClick={() => setForm({ ...form, itens: form.itens.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>)}</tbody></table></div>
      <div className="botoes"><button onClick={() => setForm({ ...form, itens: [...form.itens, { produto_id: null, preco: '', quantidade_minima: 1, multiplo: 1, destaque: false, ativo: true }] })}>Adicionar item</button>
        <button className="primario" onClick={() => tentar(() => api(form.id ? `${B}/catalogos/${form.id}` : `${B}/catalogos`, { method: form.id ? 'PUT' : 'POST', body: { codigo: form.codigo, nome: form.nome, canal_id: form.canal_id, tabela_preco_id: form.tabela_preco_id, condicao_pagamento_id: form.condicao_pagamento_id, pedido_minimo: form.pedido_minimo, vigencia_inicio: nulo(form.vigencia_inicio), vigencia_fim: nulo(form.vigencia_fim), clientes: form.clientes, itens: form.itens.map((i: any) => ({ ...i, preco: nulo(i.preco) })) } }), setErro, () => { setForm(null); carregar() })}>Salvar</button></div>
    </Modal>}
    {vit && <Modal titulo={`${vit.nome} — vitrine`} onFechar={() => setVit(null)} largo>
      <div className="filtros"><select value={vit.cliente_id} onChange={e => api(`${B}/catalogos/${vit.id}/vitrine?cliente_id=${e.target.value}`).then((v: any) => setVit({ ...vit, ...v, cliente_id: Number(e.target.value), qtd: {} })).catch(er => setErro(er.message))}>
        {vit.clientes.map((c: any) => <option key={c.cliente_id} value={c.cliente_id}>{c.cliente}</option>)}</select><span className="muted">Pedido mínimo {brl(vit.pedido_minimo)}</span></div>
      <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Preço</th><th className="num">Mínimo</th><th className="num">Múltiplo</th><th className="num">Disponível</th><th>Quantidade</th></tr></thead>
        <tbody>{vit.itens.map((i: any) => <tr key={i.produto_id}><td>{i.destaque ? '★ ' : ''}{i.codigo} {i.descricao}</td><td className="num">{brl(i.preco)}</td><td className="num">{num(i.quantidade_minima, 0)}</td><td className="num">{num(i.multiplo, 0)}</td><td className="num">{i.disponivel == null ? '—' : num(i.disponivel, 0)}</td>
          <td><input type="number" step={i.multiplo} style={{ width: 80 }} value={vit.qtd[i.produto_id] ?? ''} onChange={e => setVit({ ...vit, qtd: { ...vit.qtd, [i.produto_id]: e.target.value } })} /></td></tr>)}</tbody></table></div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api<any>(`${B}/catalogos/${vit.id}/pedidos`, { body: { cliente_id: vit.cliente_id, itens: Object.entries(vit.qtd).filter(([, q]) => Number(q) > 0).map(([p, q]) => ({ produto_id: Number(p), quantidade: Number(q) })) } }).then(async r => { await avisar(`Pedido de venda ${r.pedido_numero} gerado`); setVit(null) }), setErro)}>Enviar pedido</button></div>
    </Modal>}
  </>
}

// ---- Revenue operations e relatórios (caderno) -----------------------------------------------------------------------

export function RevOps() {
  const [periodo, setPeriodo] = useState({ de: hoje().slice(0, 8) + '01', ate: hoje() })
  const [dados, setDados] = useState<any | null>(null)
  const [tipo, setTipo] = useState('vendedor')
  const [rel, setRel] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const p = `de=${periodo.de}&ate=${periodo.ate}`
    setErro('')
    api(`${B}/revops?${p}`).then(setDados).catch(e => setErro(e.message))
    api(`${B}/relatorios/${tipo}?${p}`).then(setRel).catch(e => setErro(e.message))
  }, [periodo, tipo])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Revenue operations</h1></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><input type="date" value={periodo.de} onChange={e => setPeriodo({ ...periodo, de: e.target.value })} /><input type="date" value={periodo.ate} onChange={e => setPeriodo({ ...periodo, ate: e.target.value })} /></div>
    {dados && <>
      <div className="cards">
        <Kpi rotulo="Receita" valor={brl(dados.vendas.receita)} /><Kpi rotulo="Margem" valor={`${brl(dados.vendas.margem)} (${num(dados.vendas.margem_percentual, 1)}%)`} />
        <Kpi rotulo="Atingimento da meta" valor={dados.vendas.atingimento == null ? '—' : `${num(dados.vendas.atingimento, 1)}%`} />
        <Kpi rotulo="Pipeline ponderado" valor={brl(dados.pipeline.ponderado)} /><Kpi rotulo="Previsão no período" valor={brl(dados.pipeline.previsao_no_periodo)} />
        <Kpi rotulo="Cobertura do que falta" valor={dados.vendas.cobertura_pipeline == null ? '—' : `${num(dados.vendas.cobertura_pipeline, 2)}x`} />
        <Kpi rotulo="Conversão de leads" valor={`${num(dados.leads.conversao, 1)}% de ${dados.leads.recebidos}`} />
        <Kpi rotulo="Taxa de ganho" valor={`${num(dados.oportunidades.taxa_ganho, 1)}%`} /><Kpi rotulo="Ciclo médio" valor={dados.oportunidades.ciclo_medio_dias == null ? '—' : `${num(dados.oportunidades.ciclo_medio_dias, 1)} dias`} />
        <Kpi rotulo="Ticket médio" valor={brl(dados.oportunidades.ticket_medio)} /><Kpi rotulo="Orçamentos convertidos" valor={`${dados.orcamentos.convertidos} de ${dados.orcamentos.emitidos}`} />
      </div>
      <h3>Funil por estágio</h3>
      <div className="tabela"><table><thead><tr><th>Estágio</th><th className="num">Oportunidades</th><th className="num">Valor</th><th className="num">Ponderado</th></tr></thead>
        <tbody>{dados.pipeline.por_estagio.map((e: any) => <tr key={e.nome}><td>{e.nome}</td><td className="num">{e.quantidade}</td><td className="num">{brl(e.valor)}</td><td className="num">{brl(e.ponderado)}</td></tr>)}</tbody></table></div>
      {dados.oportunidades.motivos_perda.length > 0 && <p className="muted">Motivos de perda: {dados.oportunidades.motivos_perda.map((m: any) => `${m.motivo} (${m.quantidade})`).join(' · ')}</p>}
      <h3>Margem consolidada das formalizações por marca</h3>
      <div className="tabela"><table><thead><tr><th>Marca</th><th className="num">Formalizações</th><th className="num">Valor líquido</th><th className="num">Margem</th><th className="num">%</th><th className="num">Abaixo da mínima</th></tr></thead>
        <tbody>{dados.margem_formalizacoes.map((m: any) => <tr key={m.marca_id}><td>{m.marca}</td><td className="num">{m.formalizacoes}</td><td className="num">{brl(m.valor_liquido)}</td><td className="num">{brl(m.margem_valor)}</td><td className="num">{num(m.margem_percentual, 1)}%</td><td className="num">{m.abaixo_minima}</td></tr>)}</tbody></table>
        {dados.margem_formalizacoes.length === 0 && <div className="vazio">Sem formalizações no período.</div>}</div>
    </>}
    <h3>Relatórios comerciais</h3>
    <div className="abas">{[['vendedor', 'Por vendedor'], ['cliente', 'Por cliente'], ['produto', 'Por produto'], ['abc', 'Curva ABC de clientes']].map(([k, n]) => <button key={k} className={tipo === k ? 'ativa' : ''} onClick={() => setTipo(k)}>{n}</button>)}</div>
    {rel && <div className="tabela"><table><thead><tr><th>Nome</th><th className="num">Documentos</th><th className="num">Receita</th><th className="num">Custo</th><th className="num">Margem</th><th className="num">Margem %</th><th className="num">Participação</th>{tipo === 'abc' && <><th className="num">Acumulado</th><th>Classe</th></>}</tr></thead>
      <tbody>{rel.linhas.map((l: any) => <tr key={String(l.id)}><td>{l.nome}</td><td className="num">{l.documentos}</td><td className="num">{brl(l.receita)}</td><td className="num">{brl(l.custo)}</td><td className="num">{brl(l.margem)}</td><td className="num">{num(l.margem_percentual, 1)}%</td><td className="num">{num(l.participacao, 1)}%</td>
        {tipo === 'abc' && <><td className="num">{num(l.acumulado, 1)}%</td><td>{l.classe}</td></>}</tr>)}</tbody></table>
      {rel.linhas.length === 0 && <div className="vazio">Sem vendas no período.</div>}</div>}
  </>
}

// ---- Canais e equipes (caderno) --------------------------------------------------------------------------------------

export function EquipesCanais() {
  const aux = useAux(['vendedores', 'regioes'])
  const [canais, setCanais] = useState<any[]>([])
  const [equipes, setEquipes] = useState<any[]>([])
  const [canal, setCanal] = useState<any | null>(null)
  const [equipe, setEquipe] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/canais`).then(setCanais).catch(e => setErro(e.message))
    api<any[]>(`${B}/equipes`).then(setEquipes).catch(e => setErro(e.message))
  }, [])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Equipes e canais de venda</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button onClick={() => setCanal({ codigo: '', nome: '', tipo: 'LOJA', ativo: true })}>Novo canal</button>
      <button className="primario" onClick={() => setEquipe({ codigo: '', nome: '', canal_id: null, regiao_id: null, gerente_id: null, ativo: true, membros: [] })}>Nova equipe</button></div></div>
    {erro && <div className="erro">{erro}</div>}
    <h3>Canais</h3>
    <div className="tabela"><table><thead><tr><th>Código</th><th>Nome</th><th>Tipo</th><th>Situação</th><th></th></tr></thead>
      <tbody>{canais.map(c => <tr key={c.id}><td>{c.codigo}</td><td>{c.nome}</td><td>{c.tipo}</td><td><Situacao s={c.ativo ? 'ATIVO' : 'CANCELADO'} /></td><td><button className="pequeno" onClick={() => setCanal({ ...c })}>Editar</button></td></tr>)}</tbody></table></div>
    <h3>Equipes</h3>
    <div className="tabela"><table><thead><tr><th>Código</th><th>Nome</th><th>Canal</th><th>Membros</th><th>Situação</th><th></th></tr></thead>
      <tbody>{equipes.map(e => <tr key={e.id}><td>{e.codigo}</td><td>{e.nome}</td><td>{canais.find(c => c.id === e.canal_id)?.nome ?? '—'}</td><td>{e.membros.map((m: any) => `${m.vendedor}${m.papel === 'LIDER' ? ' (líder)' : ''}`).join(', ')}</td>
        <td><Situacao s={e.ativo ? 'ATIVO' : 'CANCELADO'} /></td><td><button className="pequeno" onClick={() => setEquipe({ ...e, membros: e.membros.map((m: any) => ({ vendedor_id: m.vendedor_id, papel: m.papel })) })}>Editar</button></td></tr>)}</tbody></table></div>
    {canal && <Modal titulo="Canal de venda" onFechar={() => setCanal(null)} estreito>
      <div className="form">
        <label>Código<input value={canal.codigo} onChange={e => setCanal({ ...canal, codigo: e.target.value })} /></label>
        <label className="span2">Nome<input value={canal.nome} onChange={e => setCanal({ ...canal, nome: e.target.value })} /></label>
        <label>Tipo<select value={canal.tipo} onChange={e => setCanal({ ...canal, tipo: e.target.value })}>{['LOJA', 'B2B', 'ECOMMERCE', 'REPRESENTANTE', 'INSIDE_SALES', 'MARKETPLACE'].map(t => <option key={t}>{t}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={canal.ativo} onChange={e => setCanal({ ...canal, ativo: e.target.checked })} />Ativo</label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api(canal.id ? `${B}/canais/${canal.id}` : `${B}/canais`, { method: canal.id ? 'PUT' : 'POST', body: canal }), setErro, () => { setCanal(null); carregar() })}>Salvar</button></div>
    </Modal>}
    {equipe && <Modal titulo="Equipe de vendas" onFechar={() => setEquipe(null)}>
      <div className="form">
        <label>Código<input value={equipe.codigo} onChange={e => setEquipe({ ...equipe, codigo: e.target.value })} /></label>
        <label className="span2">Nome<input value={equipe.nome} onChange={e => setEquipe({ ...equipe, nome: e.target.value })} /></label>
        <label>Canal<Sel itens={canais} value={equipe.canal_id} vazio="—" onChange={v => setEquipe({ ...equipe, canal_id: v })} /></label>
        <label>Região<Sel itens={aux('regioes')} value={equipe.regiao_id} vazio="—" onChange={v => setEquipe({ ...equipe, regiao_id: v })} /></label>
        <label className="check"><input type="checkbox" checked={equipe.ativo} onChange={e => setEquipe({ ...equipe, ativo: e.target.checked })} />Ativa</label>
      </div>
      <h3>Membros</h3>
      {equipe.membros.map((m: any, i: number) => <div key={i} className="filtros">
        <Sel itens={aux('vendedores')} value={m.vendedor_id} vazio="Vendedor…" onChange={v => setEquipe({ ...equipe, membros: equipe.membros.map((x: any, j: number) => j === i ? { ...x, vendedor_id: v } : x) })} />
        <select value={m.papel} onChange={e => setEquipe({ ...equipe, membros: equipe.membros.map((x: any, j: number) => j === i ? { ...x, papel: e.target.value } : x) })}><option>VENDEDOR</option><option>LIDER</option></select>
        <button className="pequeno" onClick={() => setEquipe({ ...equipe, membros: equipe.membros.filter((_: any, j: number) => j !== i) })}>×</button></div>)}
      <div className="botoes"><button onClick={() => setEquipe({ ...equipe, membros: [...equipe.membros, { vendedor_id: null, papel: 'VENDEDOR' }] })}>Adicionar membro</button>
        <button className="primario" onClick={() => tentar(() => api(equipe.id ? `${B}/equipes/${equipe.id}` : `${B}/equipes`, { method: equipe.id ? 'PUT' : 'POST', body: equipe }), setErro, () => { setEquipe(null); carregar() })}>Salvar</button></div>
    </Modal>}
  </>
}
