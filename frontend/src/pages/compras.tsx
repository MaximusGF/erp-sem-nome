import { useCallback, useEffect, useState } from 'react'
import { api, baixar, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'
import { Carregando } from '../components/Casca'
import { type Etapa, LinhaEtapas, ProximaAcao } from '../components/Fluxo'

const STATUS = ['RASCUNHO', 'EM_APROVACAO', 'APROVADA', 'EM_COTACAO', 'COTACAO_APROVADA', 'ORDEM_EMITIDA',
  'CONCLUIDA', 'REPROVADA', 'CANCELADA']

// Etapas e próximo passo da requisição (só apresentação: as transições continuam no backend).
const ETAPAS_REQUISICAO: Etapa[] = [
  { nome: 'Rascunho', estados: ['RASCUNHO'] },
  { nome: 'Aprovação', estados: ['EM_APROVACAO', 'APROVADA'] },
  { nome: 'Cotação', estados: ['EM_COTACAO', 'COTACAO_APROVADA'] },
  { nome: 'Ordem de compra', estados: ['ORDEM_EMITIDA'] },
  { nome: 'Concluída', estados: ['CONCLUIDA'] },
]
const PROXIMO_PASSO: Record<string, string> = {
  RASCUNHO: 'Revise os itens e o valor estimado e envie para aprovação.',
  APROVADA: 'Requisição aprovada: registre as cotações dos fornecedores.',
  EM_COTACAO: 'Registre as cotações e escolha a vencedora na tabela de cotações.',
  COTACAO_APROVADA: 'Cotação vencedora escolhida: emita a ordem de compra.',
  ORDEM_EMITIDA: 'Ordem de compra emitida. Conclua a requisição quando o processo terminar.',
  CONCLUIDA: 'Requisição concluída — sem próxima ação.',
  REPROVADA: 'Requisição reprovada. Para ajustar e reenviar, reabra como rascunho.',
  CANCELADA: 'Requisição cancelada — sem próxima ação.',
}

type Item = { produto_id?: string; descricao: string; unidade: string; quantidade: string; valor_estimado: string }
const ITEM_VAZIO: Item = { descricao: '', unidade: 'UN', quantidade: '1', valor_estimado: '0' }

// ---- Requisições -------------------------------------------------------------

export function Requisicoes() {
  const { pode } = useAuth()
  const [linhas, setLinhas] = useState<any[] | null>(null)
  const [filtro, setFiltro] = useState({ status: '', q: '' })
  const [termo, setTermo] = useState('')
  const [fornecedores, setFornecedores] = useState<any[]>([])
  const [condicoes, setCondicoes] = useState<any[]>([])
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [categorias, setCategorias] = useState<any[]>([])
  const [centros, setCentros] = useState<any[]>([])
  const [locais, setLocais] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [form, setForm] = useState<any | null>(null)      // nova/editar requisição
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [cotando, setCotando] = useState<any | null>(null) // modal de cotação
  const [emitindo, setEmitindo] = useState<any | null>(null)

  const fornecedorNome = (id: number) => fornecedores.find(f => f.id === id)?.nome ?? `#${id}`

  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (filtro.status) qs.set('status', filtro.status)
    if (filtro.q) qs.set('q', filtro.q)
    api(`/compras/requisicoes?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [filtro])

  useEffect(() => { carregar() }, [carregar])
  // a busca espera a pessoa parar de digitar antes de consultar
  useEffect(() => {
    const t = setTimeout(() => setFiltro(f => (f.q === termo ? f : { ...f, q: termo })), 300)
    return () => clearTimeout(t)
  }, [termo])
  useEffect(() => {
    api('/cadastros/parceiros?ativo=true&eh_fornecedor=true').then(setFornecedores).catch(() => {})
    api('/cadastros/condicoes-pagamento?ativo=true').then(setCondicoes).catch(() => {})
    api('/cadastros/naturezas?ativo=true').then(ns => setNaturezas(ns.filter((n: any) => n.tipo === 'DESPESA'))).catch(() => {})
    api('/cadastros/produtos?ativo=true').then(setProdutos).catch(() => {})
    api('/compras/categorias?ativo=true').then(setCategorias).catch(() => {})
    api('/contabil/centros-custo').then(setCentros).catch(() => {})
    api('/estoque/locais').then(setLocais).catch(() => {})
  }, [])

  const executar = async (fn: () => Promise<unknown>, depois?: () => void) => {
    try { setErro(''); await fn(); depois?.(); carregar() } catch (e: any) { setErro(e.message) }
  }
  const recarregarDetalhe = (id: number) => api(`/compras/requisicoes/${id}`).then(setDetalhe).catch(e => setErro(e.message))

  const total = (itens: Item[]) => itens.reduce((s, i) => s + Number(i.quantidade || 0) * Number(i.valor_estimado || 0), 0)

  const salvarRequisicao = (f: any) => executar(() => {
    const corpo = {
      titulo: f.titulo, setor: f.setor || null, categoria: f.categoria || null, justificativa: f.justificativa || null,
      urgente: !!f.urgente, data_necessidade: f.data_necessidade || null, observacao: f.observacao || null,
      prioridade: f.prioridade || 'MEDIA', tipo_necessidade: f.tipo_necessidade || 'MATERIAL',
      categoria_id: f.categoria_id ? Number(f.categoria_id) : null, centro_custo_id: f.centro_custo_id ? Number(f.centro_custo_id) : null,
      natureza_id: f.natureza_id ? Number(f.natureza_id) : null,
      itens: f.itens.map((i: Item) => ({
        produto_id: i.produto_id ? Number(i.produto_id) : null, descricao: i.descricao, unidade: i.unidade,
        quantidade: Number(i.quantidade), valor_estimado: Number(i.valor_estimado),
      })),
    }
    return f.id ? api(`/compras/requisicoes/${f.id}`, { method: 'PUT', body: corpo })
      : api('/compras/requisicoes', { body: corpo })
  }, () => setForm(null))

  const abrirEdicao = (r: any) => setForm({
    id: r.id, titulo: r.titulo, setor: r.setor ?? '', categoria: r.categoria ?? '', justificativa: r.justificativa ?? '',
    urgente: r.urgente, data_necessidade: r.data_necessidade ?? '', observacao: r.observacao ?? '',
    prioridade: r.prioridade, tipo_necessidade: r.tipo_necessidade, categoria_id: r.categoria_id ?? '',
    centro_custo_id: r.centro_custo_id ?? '', natureza_id: r.natureza_id ?? '',
    itens: r.itens.map((i: any) => ({ produto_id: i.produto_id ? String(i.produto_id) : '', descricao: i.descricao,
      unidade: i.unidade, quantidade: String(i.quantidade), valor_estimado: String(i.valor_estimado) })),
  })

  return (
    <>
      <div className="topo">
        <h1>Requisições de compra</h1>
        {pode('CMP_COTACOES', 'incluir') && (
          <button className="primario" onClick={() => { setErro(''); setForm({ titulo: '', setor: '', categoria: '', justificativa: '', urgente: false, data_necessidade: '', observacao: '', prioridade: 'MEDIA', tipo_necessidade: 'MATERIAL', categoria_id: '', centro_custo_id: '', natureza_id: '', itens: [{ ...ITEM_VAZIO }] }) }}>
            Nova requisição
          </button>
        )}
      </div>
      <div className="filtros">
        <label>Busca<input type="search" placeholder="Título…" value={termo} onChange={e => setTermo(e.target.value)} /></label>
        <label>Status
          <select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}>
            <option value="">Todos</option>{STATUS.map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}
          </select>
        </label>
      </div>
      {erro && !form && !detalhe && !cotando && !emitindo && <div className="erro">{erro}</div>}
      {linhas === null ? <Carregando /> : <div className="tabela">
        <table>
          <thead><tr><th>Nº</th><th>Título</th><th>Setor</th><th>Status</th><th>Nível</th><th className="num">Valor estimado</th><th><span className="sr-only">Ações</span></th></tr></thead>
          <tbody>
            {linhas.map(r => (
              <tr key={r.id} className="clicavel" onClick={() => recarregarDetalhe(r.id)}>
                <td>{r.numero}</td>
                <td>{r.urgente && <span title="Urgente" aria-label="Urgente" style={{ color: 'var(--danger)' }}>⚑ </span>}{r.titulo}</td>
                <td>{r.setor}</td>
                <td><span className={`status ${r.status}`}>{rotuloCodigo(r.status)}</span></td>
                <td>{r.status === 'EM_APROVACAO' ? `Nível ${r.nivel_atual}` : ''}</td>
                <td className="num">{brl(r.valor_estimado)}</td>
                <td className="acoes"><button className="pequeno" onClick={e => { e.stopPropagation(); recarregarDetalhe(r.id) }}>Abrir</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {linhas.length === 0 && <div className="vazio">Nenhuma requisição{filtro.status || filtro.q ? ' com esses filtros' : ''}.
          {!filtro.status && !filtro.q && pode('CMP_COTACOES', 'incluir') && ' Use “Nova requisição” para pedir uma compra.'}</div>}
      </div>}

      {form && (
        <Modal titulo={form.id ? `Editar requisição ${form.titulo}` : 'Nova requisição'} onFechar={() => setForm(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={e => { e.preventDefault(); salvarRequisicao(form) }}>
            <div className="form">
              <div className="grupo-form">O que é preciso</div>
              <label className="span2">Título *<input required maxLength={150} value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
              <label className="span1">Setor<input maxLength={80} value={form.setor} onChange={e => setForm({ ...form, setor: e.target.value })} /></label>
              <label className="span1">Categoria<input maxLength={80} value={form.categoria} onChange={e => setForm({ ...form, categoria: e.target.value })} /></label>
              <label className="span2">Data necessidade<input type="date" value={form.data_necessidade} onChange={e => setForm({ ...form, data_necessidade: e.target.value })} /></label>
              <label className="check span2"><input type="checkbox" checked={form.urgente} onChange={e => setForm({ ...form, urgente: e.target.checked })} /> Urgente</label>
              <label className="span1">Prioridade<select value={form.prioridade} onChange={e => setForm({ ...form, prioridade: e.target.value })}>{['BAIXA', 'MEDIA', 'ALTA', 'URGENTE'].map(p => <option key={p} value={p}>{rotuloCodigo(p)}</option>)}</select></label>
              <label className="span1">Tipo de necessidade<select value={form.tipo_necessidade} onChange={e => setForm({ ...form, tipo_necessidade: e.target.value })}>{['MATERIAL', 'SERVICO', 'ATIVO'].map(p => <option key={p} value={p}>{rotuloCodigo(p)}</option>)}</select></label>
              <label className="span4">Justificativa<textarea rows={2} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
              <div className="grupo-form">Classificação e orçamento</div>
              <label className="span2">Categoria de compra<select value={form.categoria_id} onChange={e => setForm({ ...form, categoria_id: e.target.value })}><option value="" />{categorias.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.nome}</option>)}</select></label>
              <label className="span2">Centro de custo<select value={form.centro_custo_id} onChange={e => setForm({ ...form, centro_custo_id: e.target.value })}><option value="" />{centros.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select></label>
              <label className="span2">Natureza (orçamento)<select value={form.natureza_id} onChange={e => setForm({ ...form, natureza_id: e.target.value })}><option value="" />{naturezas.map(n => <option key={n.id} value={n.id}>{n.codigo} - {n.descricao}</option>)}</select></label>
            </div>
            <h2 style={{ marginTop: 16 }}>Itens</h2>
            <div className="tabela">
              <table>
                <thead><tr><th>Produto (opcional)</th><th>Descrição *</th><th>Un.</th><th className="num">Qtd.</th><th className="num">Vlr. unit. est.</th><th className="num">Total</th><th /></tr></thead>
                <tbody>
                  {form.itens.map((it: Item, idx: number) => {
                    const set = (campo: keyof Item, v: string) => setForm({ ...form, itens: form.itens.map((x: Item, i: number) => i === idx ? { ...x, [campo]: v } : x) })
                    return (
                      <tr key={idx}>
                        <td><select className="sem-borda" value={it.produto_id ?? ''} onChange={e => { const p = produtos.find(p => String(p.id) === e.target.value); set('produto_id', e.target.value); if (p) setForm({ ...form, itens: form.itens.map((x: Item, i: number) => i === idx ? { ...x, produto_id: e.target.value, descricao: x.descricao || p.descricao, unidade: p.unidade || x.unidade } : x) }) }}>
                          <option value="">—</option>{produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} - {p.descricao}</option>)}
                        </select></td>
                        <td><input required value={it.descricao} onChange={e => set('descricao', e.target.value)} style={{ width: '100%' }} /></td>
                        <td><input value={it.unidade} maxLength={6} onChange={e => set('unidade', e.target.value)} style={{ width: 56 }} /></td>
                        <td className="num"><input type="number" step="0.0001" min="0.0001" value={it.quantidade} onChange={e => set('quantidade', e.target.value)} style={{ width: 90, textAlign: 'right' }} /></td>
                        <td className="num"><input type="number" step="0.01" min="0" value={it.valor_estimado} onChange={e => set('valor_estimado', e.target.value)} style={{ width: 110, textAlign: 'right' }} /></td>
                        <td className="num">{brl(Number(it.quantidade || 0) * Number(it.valor_estimado || 0))}</td>
                        <td className="acoes">{form.itens.length > 1 && <button type="button" className="pequeno perigo" onClick={() => setForm({ ...form, itens: form.itens.filter((_: Item, i: number) => i !== idx) })}>×</button>}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            <div className="totais">
              <button type="button" onClick={() => setForm({ ...form, itens: [...form.itens, { ...ITEM_VAZIO }] })}>+ Item</button>
              <div><div className="rotulo">Valor estimado</div><div className="valor">{brl(total(form.itens))}</div></div>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setForm(null)}>Cancelar</button>
              <button type="submit" className="primario">Salvar rascunho</button>
            </div>
          </form>
        </Modal>
      )}

      {detalhe && (
        <DetalheRequisicao r={detalhe} erro={erro} pode={pode} fornecedorNome={fornecedorNome}
          onFechar={() => { setDetalhe(null); carregar() }}
          acao={(fn: () => Promise<unknown>, depois?: () => void) => executar(fn, () => { depois?.(); recarregarDetalhe(detalhe.id) })}
          abrirEdicao={() => { abrirEdicao(detalhe); setDetalhe(null) }}
          abrirCotacao={() => setCotando({ req: detalhe, fornecedor_id: '', condicao_pagamento_id: '', prazo_entrega_dias: '7', valor_frete: '0', observacao: '', precos: Object.fromEntries(detalhe.itens.map((i: any) => [i.id, ''])) })}
          abrirEmissao={() => setEmitindo({ req: detalhe, data_emissao: hoje(), condicao_pagamento_id: '', natureza_id: '', gerar_titulo: false, local_id: '', taxa_cambio: '', moeda: detalhe.cotacoes.find((c: any) => c.vencedora)?.moeda ?? 'BRL' })}
        />
      )}

      {cotando && (
        <Modal titulo={`Cotação — requisição ${cotando.req.numero}`} onFechar={() => setCotando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={e => {
            e.preventDefault()
            const corpo = {
              fornecedor_id: Number(cotando.fornecedor_id), condicao_pagamento_id: cotando.condicao_pagamento_id ? Number(cotando.condicao_pagamento_id) : null,
              validade: cotando.validade || null, moeda: cotando.moeda || 'BRL',
              prazo_entrega_dias: Number(cotando.prazo_entrega_dias || 0), valor_frete: Number(cotando.valor_frete || 0),
              observacao: cotando.observacao || null,
              itens: cotando.req.itens.filter((i: any) => i.quantidade - (i.quantidade_atendida_estoque || 0) > 0).map((i: any) => ({ requisicao_item_id: i.id, preco_unitario: Number(cotando.precos[i.id] || 0), aliquota_ipi: Number(cotando.ipi?.[i.id] || 0) })),
            }
            executar(() => api(`/compras/requisicoes/${cotando.req.id}/cotacoes`, { body: corpo }),
              () => { setCotando(null); recarregarDetalhe(cotando.req.id) })
          }}>
            <div className="form">
              <label className="span2">Fornecedor *
                <select required value={cotando.fornecedor_id} onChange={e => setCotando({ ...cotando, fornecedor_id: e.target.value })}>
                  <option value="" />{fornecedores.map(f => <option key={f.id} value={f.id}>{f.nome}</option>)}
                </select>
              </label>
              <label className="span2">Condição de pagamento
                <select value={cotando.condicao_pagamento_id} onChange={e => setCotando({ ...cotando, condicao_pagamento_id: e.target.value })}>
                  <option value="" />{condicoes.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}
                </select>
              </label>
              <label className="span1">Prazo entrega (dias)<input type="number" min="0" value={cotando.prazo_entrega_dias} onChange={e => setCotando({ ...cotando, prazo_entrega_dias: e.target.value })} /></label>
              <label className="span1">Frete<input type="number" step="0.01" min="0" value={cotando.valor_frete} onChange={e => setCotando({ ...cotando, valor_frete: e.target.value })} /></label>
              <label className="span1">Validade<input type="date" value={cotando.validade ?? ''} onChange={e => setCotando({ ...cotando, validade: e.target.value })} /></label>
              <label className="span1">Moeda<select value={cotando.moeda ?? 'BRL'} onChange={e => setCotando({ ...cotando, moeda: e.target.value })}>{['BRL', 'USD', 'EUR'].map(m => <option key={m}>{m}</option>)}</select></label>
              <label className="span2">Observação<input maxLength={255} value={cotando.observacao} onChange={e => setCotando({ ...cotando, observacao: e.target.value })} /></label>
            </div>
            <div className="tabela" style={{ marginTop: 12 }}>
              <table>
                <thead><tr><th>Item</th><th className="num">Qtd.</th><th className="num">Preço unit.</th><th className="num">IPI %</th><th className="num">Total</th></tr></thead>
                <tbody>
                  {cotando.req.itens.map((i: any) => (
                    <tr key={i.id}>
                      <td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)} {i.unidade}</td>
                      <td className="num"><input type="number" step="0.01" min="0" value={cotando.precos[i.id]} onChange={e => setCotando({ ...cotando, precos: { ...cotando.precos, [i.id]: e.target.value } })} style={{ width: 110, textAlign: 'right' }} /></td>
                      <td className="num"><input type="number" step="0.01" min="0" value={cotando.ipi?.[i.id] ?? ''} onChange={e => setCotando({ ...cotando, ipi: { ...(cotando.ipi ?? {}), [i.id]: e.target.value } })} style={{ width: 70, textAlign: 'right' }} /></td>
                      <td className="num">{brl(Number(i.quantidade) * Number(cotando.precos[i.id] || 0))}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="totais"><div><div className="rotulo">Total da cotação</div><div className="valor">{brl(cotando.req.itens.reduce((s: number, i: any) => s + Number(i.quantidade) * Number(cotando.precos[i.id] || 0), 0) + Number(cotando.valor_frete || 0))}</div></div></div>
            <div className="botoes"><button type="button" onClick={() => setCotando(null)}>Cancelar</button><button type="submit" className="primario">Adicionar cotação</button></div>
          </form>
        </Modal>
      )}

      {emitindo && (
        <Modal estreito titulo={`Emitir ordem de compra — requisição ${emitindo.req.numero}`} onFechar={() => setEmitindo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={e => {
            e.preventDefault()
            executar(() => api(`/compras/requisicoes/${emitindo.req.id}/ordem`, { body: {
              data_emissao: emitindo.data_emissao || null, condicao_pagamento_id: emitindo.condicao_pagamento_id ? Number(emitindo.condicao_pagamento_id) : null,
              natureza_id: emitindo.natureza_id ? Number(emitindo.natureza_id) : null, gerar_titulo: !!emitindo.gerar_titulo,
              local_id: emitindo.local_id ? Number(emitindo.local_id) : null, taxa_cambio: emitindo.taxa_cambio ? Number(emitindo.taxa_cambio) : null,
            } }), () => { setEmitindo(null); recarregarDetalhe(emitindo.req.id) })
          }}>
            <div className="form">
              <label className="span2">Data de emissão<input type="date" value={emitindo.data_emissao} onChange={e => setEmitindo({ ...emitindo, data_emissao: e.target.value })} /></label>
              <label className="span2">Condição de pagamento
                <select value={emitindo.condicao_pagamento_id} onChange={e => setEmitindo({ ...emitindo, condicao_pagamento_id: e.target.value })}>
                  <option value="">(a da cotação vencedora)</option>{condicoes.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}
                </select>
              </label>
              <label className="span4">Natureza financeira (despesa)
                <select value={emitindo.natureza_id} onChange={e => setEmitindo({ ...emitindo, natureza_id: e.target.value })}>
                  <option value="" />{naturezas.map(n => <option key={n.id} value={n.id}>{n.codigo} - {n.descricao}</option>)}
                </select>
              </label>
              <label className="span2">Almoxarifado de entrega<select value={emitindo.local_id} onChange={e => setEmitindo({ ...emitindo, local_id: e.target.value })}><option value="" />{locais.map(l => <option key={l.id} value={l.id}>{l.codigo} - {l.descricao}</option>)}</select></label>
              {emitindo.moeda !== 'BRL' && <label className="span2">Taxa de câmbio {emitindo.moeda} (vazio = cotação do dia)<input type="number" step="0.000001" min="0" value={emitindo.taxa_cambio} onChange={e => setEmitindo({ ...emitindo, taxa_cambio: e.target.value })} /></label>}
              <label className="check span4"><input type="checkbox" checked={emitindo.gerar_titulo} onChange={e => setEmitindo({ ...emitindo, gerar_titulo: e.target.checked })} /> Gerar o título na emissão (sem três vias). Desmarcado, o título sai da nota conferida em Compras → Notas do fornecedor.</label>
            </div>
            <div className="botoes"><button type="button" onClick={() => setEmitindo(null)}>Cancelar</button><button type="submit" className="primario">Emitir ordem</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

function DetalheRequisicao({ r, erro, pode, fornecedorNome, onFechar, acao, abrirEdicao, abrirCotacao, abrirEmissao }: any) {
  const podeAprovar = pode('CMP_COTACOES', 'aprovar')
  const podeAlterar = pode('CMP_COTACOES', 'alterar')
  const decidir = async (aprovado: boolean) => {
    const observacao = aprovado ? null : await pedirTexto('Motivo da reprovação:')
    if (!aprovado && !observacao) return
    acao(() => api(`/compras/requisicoes/${r.id}/${aprovado ? 'aprovar' : 'reprovar'}`, { body: { observacao } }))
  }
  return (
    <Modal titulo={`Requisição ${r.numero} — ${r.titulo}`} onFechar={onFechar}>
      <div className="resumo-documento">
        <div><span className="rotulo">Situação</span><span className={`status ${r.status}`}>{rotuloCodigo(r.status)}</span></div>
        <div><span className="rotulo">Valor estimado</span><strong>{brl(r.valor_estimado)}</strong></div>
        {r.setor && <div><span className="rotulo">Setor</span>{r.setor}</div>}
        {r.categoria && <div><span className="rotulo">Categoria</span>{r.categoria}</div>}
        {r.data_necessidade && <div><span className="rotulo">Necessário em</span>{dataBR(r.data_necessidade)}</div>}
        {r.urgente && <div><span className="rotulo">Urgência</span><span className="vencido">⚑ Urgente</span></div>}
      </div>
      <LinhaEtapas etapas={ETAPAS_REQUISICAO} estado={r.status} encerrado={['REPROVADA', 'CANCELADA'].includes(r.status)}
        rotulo={r.status === 'EM_APROVACAO' ? `Nível ${r.nivel_atual}` : rotuloCodigo(r.status)} titulo="Etapas da requisição" />
      {r.justificativa && <p>{r.justificativa}</p>}
      {r.motivo_reprovacao && <div className="aviso">Reprovada: {r.motivo_reprovacao}</div>}

      <ProximaAcao texto={r.status === 'EM_APROVACAO'
        ? `Aguardando a aprovação do nível ${r.nivel_atual}.${podeAprovar ? ' Você pode aprovar ou reprovar.' : ''}`
        : PROXIMO_PASSO[r.status] ?? 'Acompanhe o andamento abaixo.'}>
        {r.status === 'RASCUNHO' && pode('CMP_COTACOES', 'incluir') && <button className="primario" onClick={() => acao(() => api(`/compras/requisicoes/${r.id}/submeter`, { method: 'POST' }))}>Enviar para aprovação</button>}
        {r.status === 'EM_APROVACAO' && podeAprovar && <button className="primario" onClick={() => decidir(true)}>Aprovar nível {r.nivel_atual}</button>}
        {r.status === 'EM_APROVACAO' && podeAprovar && <button className="perigo" onClick={() => decidir(false)}>Reprovar</button>}
        {(r.status === 'APROVADA' || r.status === 'EM_COTACAO') && podeAlterar && <button className="primario" onClick={abrirCotacao}>Adicionar cotação</button>}
        {r.status === 'COTACAO_APROVADA' && pode('CMP_COTACOES', 'emitir') && <button className="primario" onClick={abrirEmissao}>Emitir ordem de compra</button>}
        {r.status === 'ORDEM_EMITIDA' && pode('CMP_COTACOES', 'concluir') && <button className="primario" onClick={() => acao(() => api(`/compras/requisicoes/${r.id}/concluir`, { method: 'POST' }))}>Concluir</button>}
        {(r.status === 'APROVADA' || r.status === 'REPROVADA') && !r.ordem_compra && pode('CMP_COTACOES', 'reabrir') && <button onClick={() => acao(() => api(`/compras/requisicoes/${r.id}/reabrir`, { method: 'POST' }))}>Reabrir (rascunho)</button>}
      </ProximaAcao>
      {erro && <div className="erro" style={{ marginTop: 12 }}>{erro}</div>}

      <div className="tabela">
        <table>
          <thead><tr><th>Item</th><th>Un.</th><th className="num">Qtd.</th><th className="num">Vlr. unit. est.</th><th className="num">Total</th></tr></thead>
          <tbody>
            {r.itens.map((i: any) => (
              <tr key={i.id}><td>{i.descricao}</td><td>{i.unidade}</td><td className="num">{num(i.quantidade, 2)}</td>
                <td className="num">{brl(i.valor_estimado)}</td><td className="num">{brl(i.quantidade * i.valor_estimado)}</td></tr>
            ))}
          </tbody>
          <tfoot><tr><td colSpan={4}><strong>Valor estimado</strong></td><td className="num"><strong>{brl(r.valor_estimado)}</strong></td></tr></tfoot>
        </table>
      </div>

      {r.aprovacoes.length > 0 && (
        <>
          <h2 style={{ marginTop: 16 }}>Trilha de aprovação</h2>
          <div className="tabela"><table>
            <thead><tr><th>Nível</th><th>Alçada</th><th>Decisão</th><th>Quando</th><th>Observação</th></tr></thead>
            <tbody>{r.aprovacoes.map((a: any) => (
              <tr key={a.ordem}><td>{a.ordem}</td><td>{a.descricao}</td>
                <td><span className={`status ${a.decisao === 'APROVADO' ? 'APROVADA' : a.decisao === 'REPROVADO' ? 'REPROVADA' : ''}`}>{rotuloCodigo(a.decisao)}</span></td>
                <td>{a.data_hora ? dataBR(a.data_hora) : ''}</td><td>{a.observacao}</td></tr>
            ))}</tbody>
          </table></div>
        </>
      )}

      {r.cotacoes.length > 0 && (
        <>
          <h2 style={{ marginTop: 16 }}>Cotações</h2>
          <div className="tabela"><table>
            <thead><tr><th>Fornecedor</th><th className="num">Prazo</th><th className="num">Frete</th><th className="num">Total</th><th /></tr></thead>
            <tbody>{r.cotacoes.map((c: any) => (
              <tr key={c.id} className={c.vencedora ? 'selecionada' : ''}>
                <td>{c.vencedora && '★ '}{fornecedorNome(c.fornecedor_id)}</td>
                <td className="num">{c.prazo_entrega_dias}d</td><td className="num">{brl(c.valor_frete)}</td>
                <td className="num">{brl(c.valor_total)}</td>
                <td className="acoes">
                  {r.status === 'EM_COTACAO' && podeAlterar && <button className="pequeno primario" onClick={() => acao(() => api(`/compras/requisicoes/${r.id}/cotacoes/${c.id}/vencedora`, { method: 'POST' }))}>Escolher</button>}
                  {r.status === 'EM_COTACAO' && podeAlterar && !c.vencedora && <button className="pequeno perigo" onClick={async () => (await confirmar('Remover esta cotação?')) && acao(() => api(`/compras/requisicoes/${r.id}/cotacoes/${c.id}`, { method: 'DELETE' }))}>×</button>}
                </td>
              </tr>
            ))}</tbody>
          </table></div>
        </>
      )}

      {r.votos?.length > 0 && <p className="muted">Decisões individuais (aprovação paralela/substituto): {r.votos.map((v: any) => `nível ${v.ordem}: ${v.decisao.toLowerCase()} por #${v.usuario_id}${v.substituindo_id ? ` (substituindo #${v.substituindo_id})` : ''}`).join('; ')}</p>}
      {r.ordens?.length > 1 && <p className="muted">Requisição dividida em {r.ordens.length} OCs: {r.ordens.map((o: any) => `${o.numero} (${fornecedorNome(o.fornecedor_id)} · ${brl(o.valor_total)})`).join('; ')}</p>}
      {r.ordem_compra && (
        <div className="aviso" style={{ marginTop: 16 }}>
          Ordem de compra nº {r.ordem_compra.numero} emitida em {dataBR(r.ordem_compra.data_emissao)} · {brl(r.ordem_compra.valor_total)}
          {' · '}<a href="#" onClick={e => { e.preventDefault(); baixar(`/compras/ordens/${r.ordem_compra.id}/exportar?formato=pdf`) }}>PDF</a>
          {' · '}<a href="#" onClick={e => { e.preventDefault(); baixar(`/compras/ordens/${r.ordem_compra.id}/exportar?formato=xlsx`) }}>Excel</a>
          {' · '}<a href="/compras/p2p">Visão P2P</a>
        </div>
      )}

      <div className="botoes">
        {r.status === 'RASCUNHO' && pode('CMP_COTACOES', 'alterar') && <button onClick={abrirEdicao}>Editar</button>}
        {r.status === 'RASCUNHO' && pode('CMP_COTACOES', 'excluir') && <button className="perigo" onClick={async () => (await confirmar('Excluir a requisição?')) && acao(() => api(`/compras/requisicoes/${r.id}`, { method: 'DELETE' }), onFechar)}>Excluir</button>}
        {!['CANCELADA', 'CONCLUIDA', 'REPROVADA'].includes(r.status) && pode('CMP_COTACOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento:'); if (m) acao(() => api(`/compras/requisicoes/${r.id}/cancelar`, { body: { motivo: m } })) }}>Cancelar requisição</button>}
        <button onClick={onFechar}>Fechar</button>
      </div>
    </Modal>
  )
}

// ---- Alçadas de aprovação ----------------------------------------------------

export function Alcadas() {
  const { pode } = useAuth()
  const [linhas, setLinhas] = useState<any[]>([])
  const [perfis, setPerfis] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [form, setForm] = useState<any | null>(null)
  const nomeUsuario = (id: number | null) => usuarios.find(u => u.id === id)?.nome ?? (id ? `Usuário #${id}` : '')
  const podeEditar = pode('CMP_ALCADAS', 'incluir')

  const carregar = useCallback(() => { api('/compras/alcadas').then(setLinhas).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { api('/perfis').then((ps: any[]) => setPerfis(ps.filter(p => p.sistema === 'COMPRAS'))).catch(() => {}) }, [])
  useEffect(() => { api('/usuarios').then(setUsuarios).catch(() => {}) }, [])

  const salvar = (f: any) => {
    const corpo = { ordem: Number(f.ordem), descricao: f.descricao, valor_minimo: Number(f.valor_minimo || 0),
      perfil_id: f.perfil_id ? Number(f.perfil_id) : null, aprovador_id: f.aprovador_id ? Number(f.aprovador_id) : null, ativo: !!f.ativo,
      quorum: Number(f.quorum || 1), substituto_id: f.substituto_id ? Number(f.substituto_id) : null, substituto_ate: f.substituto_ate || null }
    const req = f.id ? api(`/compras/alcadas/${f.id}`, { method: 'PUT', body: corpo }) : api('/compras/alcadas', { body: corpo })
    req.then(() => { setErro(''); setForm(null); carregar() }).catch(e => setErro(e.message))
  }
  const excluir = async (id: number) => (await confirmar('Excluir a alçada?')) && api(`/compras/alcadas/${id}`, { method: 'DELETE' }).then(carregar).catch(e => setErro(e.message))

  return (
    <>
      <div className="topo">
        <h1>Alçadas de aprovação de compras</h1>
        {podeEditar && <button className="primario" onClick={() => { setErro(''); setForm({ ordem: (linhas.at(-1)?.ordem ?? 0) + 1, descricao: '', valor_minimo: '0', perfil_id: '', aprovador_id: '', quorum: 1, substituto_id: '', substituto_ate: '', ativo: true }) }}>Nova alçada</button>}
      </div>
      <p className="muted">Níveis em sequência (release strategy): a requisição passa por cada alçada cujo valor mínimo seja atingido, na ordem crescente.
        Quórum maior que 1 exige aprovação paralela de aprovadores distintos; o substituto (ou a delegação vigente do workflow) decide pelo aprovador ausente.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela">
        <table>
          <thead><tr><th>Ordem</th><th>Descrição</th><th className="num">Valor mínimo</th><th>Perfil aprovador</th><th>Quórum</th><th>Substituto</th><th>Ativa</th><th /></tr></thead>
          <tbody>
            {linhas.map(a => (
              <tr key={a.id}>
                <td>{a.ordem}</td><td>{a.descricao}</td><td className="num">{brl(a.valor_minimo)}</td>
                <td>{perfis.find(p => p.id === a.perfil_id)?.nome ?? (a.aprovador_id ? nomeUsuario(a.aprovador_id) : '—')}</td>
                <td>{a.quorum ?? 1}</td><td>{a.substituto_id ? `${nomeUsuario(a.substituto_id)}${a.substituto_ate ? ` até ${dataBR(a.substituto_ate)}` : ''}` : ''}</td>
                <td>{a.ativo ? 'Sim' : 'Não'}</td>
                <td className="acoes">{podeEditar && <>
                  <button className="pequeno" onClick={() => { setErro(''); setForm({ id: a.id, ordem: a.ordem, descricao: a.descricao, valor_minimo: String(a.valor_minimo), perfil_id: a.perfil_id ? String(a.perfil_id) : '', aprovador_id: a.aprovador_id ? String(a.aprovador_id) : '', quorum: a.quorum ?? 1, substituto_id: a.substituto_id ? String(a.substituto_id) : '', substituto_ate: a.substituto_ate ?? '', ativo: a.ativo }) }}>Editar</button>
                  <button className="pequeno perigo" onClick={async () => await excluir(a.id)}>Excluir</button>
                </>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {linhas.length === 0 && <div className="vazio">Nenhuma alçada configurada — requisições serão aprovadas diretamente.</div>}
      </div>

      {form && (
        <Modal estreito titulo={form.id ? 'Editar alçada' : 'Nova alçada'} onFechar={() => setForm(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={e => { e.preventDefault(); salvar(form) }}>
            <div className="form">
              <label className="span1">Ordem *<input type="number" min="1" required value={form.ordem} onChange={e => setForm({ ...form, ordem: e.target.value })} /></label>
              <label className="span3">Descrição *<input required maxLength={80} value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
              <label className="span2">Valor mínimo<input type="number" step="0.01" min="0" value={form.valor_minimo} onChange={e => setForm({ ...form, valor_minimo: e.target.value })} /></label>
              <label className="span2">Perfil aprovador
                <select value={form.perfil_id} onChange={e => setForm({ ...form, perfil_id: e.target.value })}>
                  <option value="" />{perfis.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}
                </select>
              </label>
              <label className="span2">ou aprovador específico
                <select value={form.aprovador_id} onChange={e => setForm({ ...form, aprovador_id: e.target.value })}>
                  <option value="" />{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}
                </select>
              </label>
              <label className="span1">Quórum (aprovação paralela)<input type="number" min="1" max="10" value={form.quorum} onChange={e => setForm({ ...form, quorum: e.target.value })} /></label>
              <label className="span2">Substituto do aprovador
                <select value={form.substituto_id} onChange={e => setForm({ ...form, substituto_id: e.target.value })}>
                  <option value="" />{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}
                </select>
              </label>
              <label className="span1">Substituto até<input type="date" value={form.substituto_ate} onChange={e => setForm({ ...form, substituto_ate: e.target.value })} /></label>
              <label className="check span4"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativa</label>
            </div>
            <div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button type="submit" className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}
