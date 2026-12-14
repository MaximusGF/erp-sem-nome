// Portal do cliente e e-commerce (Atlas ERP-0290 a ERP-0301) — acesso externo com login próprio
import { useCallback, useEffect, useState } from 'react'
import { Link, Navigate, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import { brl, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { criarApi, LoginPortal, Situacao, tentar, tokenPortal } from './portal_externo' // claude-2 — topo: MolduraCliente
import { confirmar, pedirTexto } from '../components/Dialogo'
import { buscarCep, enderecoDoCep } from '../cep'
import { AtendimentoCliente, Avisos, Garantias, InicioCliente, MeusProjetos, MolduraCliente, PagamentosCliente, Projeto, useConfigPortal } from './portal_rastreio' // claude-2 — rastreio do pedido e telas simplificadas

/** CEP completo traz rua, bairro, cidade e UF (a API do portal não recebe código IBGE); só entra se o CEP não mudou
 *  enquanto a consulta voltava. Sem resposta do serviço de CEP, nada muda e o cliente digita. */
function preencherPeloCep(cep: string, set: (f: (x: any) => any) => void) {
  buscarCep(cep).then(r => {
    if (!r) return
    set((x: any) => {
      if (!x || x.cep !== cep) return x
      const { codigo_ibge: _ibge, ...e } = enderecoDoCep(r, x)
      return { ...x, ...e }
    })
  })
}

const { api, baixar, imagem } = criarApi('cliente')
const B = '/portal-cliente'
const dataHora = (s?: string | null) => (s ? `${dataBR(s)} ${s.slice(11, 16)}` : '—')
const ITENS: [string, string][] = [[B, 'Início'], [`${B}/meus-projetos`, 'Acompanhar pedido'], // claude-2 — rastreio
  [`${B}/catalogo`, 'Catálogo'], [`${B}/carrinho`, 'Carrinho'],
  [`${B}/pedidos`, 'Meus pedidos'], [`${B}/pagamentos`, 'Pagamentos'], [`${B}/entregas`, 'Entregas'], [`${B}/agenda`, 'Agenda de entrega'],
  [`${B}/devolucoes`, 'Devoluções'], [`${B}/chamados`, 'Atendimento'], [`${B}/avaliacoes`, 'Avaliações'], [`${B}/cadastro`, 'Meu cadastro'],
  [`${B}/prazos`, 'Prazos prometidos'], // claude-2 — V10-COM-06
  [`${B}/avisos`, 'Avisos'], [`${B}/garantias`, 'Garantias']] // claude-2 — rastreio do pedido (11/12/2026)
const SO_LOJA = [`${B}/catalogo`, `${B}/carrinho`] // claude-2 — some do menu com a loja virtual desligada

function useCarregar<T>(caminho: string | null, inicial: T): [T, () => void, string, (m: string) => void] {
  const [dados, setDados] = useState<T>(inicial)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { if (caminho) api<T>(caminho).then(setDados).catch(e => setErro(e.message)) }, [caminho])
  useEffect(carregar, [carregar])
  return [dados, carregar, erro, setErro]
}

// ---- área do cliente (ERP-0291) -----------------------------------------------------------------
function Area() {
  const [d, , erro] = useCarregar<any>('/area', null)
  if (erro) return <div className="erro">{erro}</div>
  if (!d) return <div className="carregando">Carregando…</div>
  return (
    <>
      <div className="topo"><h1>Olá, {d.contexto.cliente_usuario}</h1><span className="muted">{d.contexto.empresa_vendedora} · {d.contexto.politica_preco}</span></div>
      <div className="cards">
        <div className="card kpi"><span>Pedidos recentes</span><strong>{d.pedidos_recentes.length}</strong></div>
        <div className="card kpi"><span>Entregas em trânsito</span><strong>{d.entregas_em_transito.length}</strong></div>
        <div className={`card kpi${d.faturas_em_aberto.vencidas ? ' alerta' : ''}`}><span>Faturas em aberto</span><strong>{brl(d.faturas_em_aberto.total)}</strong></div>
        <div className="card kpi"><span>Chamados abertos</span><strong>{d.chamados_abertos.length}</strong></div>
        <div className="card kpi"><span>Créditos disponíveis</span><strong>{brl(d.creditos_disponiveis)}</strong></div>
      </div>
      <h3>Notificações</h3>
      <div className="tabela"><table><thead><tr><th>Categoria</th><th>Mensagem</th><th>Data</th></tr></thead>
        <tbody>{d.notificacoes.map((n: any, i: number) => <tr key={i}><td>{n.categoria}</td><td>{n.mensagem}</td><td>{dataBR(String(n.data))}</td></tr>)}</tbody></table>
        {d.notificacoes.length === 0 && <div className="vazio">Nada pendente.</div>}</div>
      <h3>Pedidos recentes</h3>
      <TabelaPedidos pedidos={d.pedidos_recentes} />
    </>
  )
}

// ---- catálogo e produto (ERP-0293, ERP-0294) -------------------------------------------------------
function Foto({ produto, imagemId, tamanho = 64 }: { produto: number; imagemId?: number; tamanho?: number }) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => { imagem(`/catalogo/${produto}/imagem${imagemId ? `?imagem_id=${imagemId}` : ''}`).then(setUrl) }, [produto, imagemId])
  return url ? <img src={url} alt="" style={{ width: tamanho, height: tamanho, objectFit: 'cover', borderRadius: 6 }} /> : <div className="muted" style={{ width: tamanho }}>sem foto</div>
}

function Catalogo() {
  const [filtro, setFiltro] = useState({ busca: '', categoria_id: '', marca_id: '' })
  const qs = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v) as [string, string][]).toString()
  const [d, , erro, setErro] = useCarregar<any>(`/catalogo${qs ? `?${qs}` : ''}`, null)
  const [ok, setOk] = useState('')
  const incluir = (id: number) => tentar(() => api('/carrinho/itens', { body: { produto_id: id, quantidade: 1 } }), setErro, () => setOk('Item incluído no carrinho'))
  return (
    <>
      <div className="topo"><h1>Catálogo</h1>{d && <span className="muted">Preços: {d.politica_preco} ({d.moeda})</span>}</div>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="aviso">{ok}</div>}
      <div className="filtros">
        <input placeholder="Buscar por nome, SKU ou EAN" value={filtro.busca} onChange={e => setFiltro({ ...filtro, busca: e.target.value })} />
        <select value={filtro.categoria_id} onChange={e => setFiltro({ ...filtro, categoria_id: e.target.value })}><option value="">Todas as categorias</option>{d?.categorias.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select>
        <select value={filtro.marca_id} onChange={e => setFiltro({ ...filtro, marca_id: e.target.value })}><option value="">Todas as marcas</option>{d?.marcas.map((m: any) => <option key={m.id} value={m.id}>{m.nome}</option>)}</select>
      </div>
      <div className="tabela"><table><thead><tr><th>Foto</th><th>SKU</th><th>Produto</th><th>Marca</th><th className="num">Preço</th><th className="num">Estoque</th><th>Prazo</th><th /></tr></thead>
        <tbody>{d?.itens.map((p: any) => <tr key={p.id}>
          <td>{p.foto ? <Foto produto={p.id} /> : <span className="muted">—</span>}</td><td>{p.sku}</td>
          <td><Link to={`${B}/catalogo/${p.id}`}>{p.descricao}</Link></td><td>{p.marca ?? '—'}</td>
          <td className="num">{brl(p.preco)}</td><td className="num">{p.estoque === null ? 'sob encomenda' : num(p.estoque, 0)}</td>
          <td>{p.prazo_entrega_dias} dia(s)</td><td><button className="pequeno primario" onClick={() => incluir(p.id)}>Adicionar</button></td></tr>)}</tbody></table>
        {d && d.itens.length === 0 && <div className="vazio">Nenhum produto encontrado.</div>}</div>
    </>
  )
}

function Produto() {
  const { id } = useParams()
  const [p, , erro, setErro] = useCarregar<any>(`/catalogo/${id}`, null)
  const [qtd, setQtd] = useState(1)
  const [ok, setOk] = useState('')
  if (erro) return <div className="erro">{erro}</div>
  if (!p) return <div className="carregando">Carregando…</div>
  return (
    <>
      <div className="topo"><h1>{p.descricao}</h1><Link to={`${B}/catalogo`}>← Catálogo</Link></div>
      {ok && <div className="aviso">{ok}</div>}
      <div className="form">
        <div className="span2" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {p.galeria.length ? p.galeria.map((g: any) => <Foto key={g.id} produto={p.id} imagemId={g.id} tamanho={g.principal ? 220 : 90} />) : <div className="vazio">Sem imagens</div>}
        </div>
        <div className="span2 card">
          <p>SKU {p.sku}{p.marca ? ` · ${p.marca}` : ''}{p.cor_acabamento ? ` · ${p.cor_acabamento}` : ''}</p>
          <h2>{brl(p.preco)} <small className="muted">/ {p.unidade}</small></h2>
          <p>Disponibilidade: {p.disponibilidade === null ? 'sob encomenda' : `${num(p.disponibilidade, 0)} em estoque`} · entrega em {p.prazo_entrega_dias} dia(s)</p>
          <p>Frete estimado: {p.frete_estimado ? `${brl(p.frete_estimado.valor)} em ${p.frete_estimado.prazo_dias} dia(s) úteis (${p.frete_estimado.transportadora})` : 'calculado no pedido'}</p>
          <div className="botoes"><input type="number" min={1} value={qtd} onChange={e => setQtd(Number(e.target.value))} style={{ width: 80 }} />
            <button className="primario" onClick={() => tentar(() => api('/carrinho/itens', { body: { produto_id: p.id, quantidade: qtd } }), setErro, () => setOk('Incluído no carrinho'))}>Adicionar ao carrinho</button></div>
        </div>
      </div>
      <h3>Ficha técnica</h3>
      <div className="tabela"><table><tbody>{p.ficha_tecnica.map((a: any, i: number) => <tr key={i}><td>{a.grupo ?? ''}</td><td>{a.nome}</td><td>{a.valor} {a.unidade ?? ''}</td></tr>)}</tbody></table>
        {p.ficha_tecnica.length === 0 && <div className="vazio">Sem ficha técnica.</div>}</div>
      {p.variacoes.length > 0 && <><h3>Variações</h3>
        <div className="tabela"><table><thead><tr><th>Atributo</th><th>Opção</th><th>SKU</th><th className="num">Preço</th></tr></thead>
          <tbody>{p.variacoes.map((v: any, i: number) => <tr key={i}><td>{v.atributo}</td><td>{v.opcao}</td><td><Link to={`${B}/catalogo/${v.produto_id}`}>{v.sku}</Link></td><td className="num">{brl(v.preco)}</td></tr>)}</tbody></table></div></>}
    </>
  )
}

// ---- carrinho e checkout (ERP-0295, ERP-0296) -------------------------------------------------------
function Carrinho() {
  const navigate = useNavigate()
  const [c, recarregar, erro, setErro] = useCarregar<any>('/carrinho', null)
  const [cad] = useCarregar<any>('/cadastro', null)
  const [cupom, setCupom] = useState('')
  const [condicoes] = useCarregar<any[]>('/checkout/condicoes', [])
  const [meios] = useCarregar<any>('/checkout/meios', null)
  const [chk, setChk] = useState<any>({ condicao_pagamento_id: '', forma_pagamento: 'BOLETO', token_pagamento: '', bandeira: '', parcelas: 1, termos_aceitos: false, observacao: '' })
  const [feito, setFeito] = useState<any | null>(null)
  if (feito) return <PagamentoDoPedido r={feito} abrir={() => navigate(`${B}/pedidos?novo=${feito.movimento_id}`)} />
  if (!c) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const alterar = (id: number, quantidade: number) => tentar(() => api(`/carrinho/itens/${id}`, { method: 'PUT', body: { quantidade } }), setErro, recarregar)
  const finalizar = () => tentar(async () => {
    const r: any = await api('/checkout', { body: { ...chk, condicao_pagamento_id: Number(chk.condicao_pagamento_id), token_pagamento: chk.token_pagamento || null, bandeira: chk.bandeira || null, endereco_entrega_id: c.endereco_entrega.id } })
    if (r.pagamento) setFeito(r)
    else navigate(`${B}/pedidos?novo=${r.movimento_id}`)
  }, setErro)
  return (
    <>
      <div className="topo"><h1>Carrinho</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>SKU</th><th>Produto</th><th className="num">Qtd</th><th className="num">Preço</th><th className="num">Desconto</th><th className="num">Total</th><th /></tr></thead>
        <tbody>{c.itens.map((i: any) => <tr key={i.id}><td>{i.sku}</td><td>{i.descricao}{i.disponivel !== null && i.disponivel < i.quantidade && <span className="alerta"> (estoque {num(i.disponivel, 0)})</span>}</td>
          <td className="num"><input type="number" min={0} value={i.quantidade} style={{ width: 80 }} onChange={e => alterar(i.id, Number(e.target.value))} /></td>
          <td className="num">{brl(i.preco_unitario)}</td><td className="num">{brl(i.desconto)}</td><td className="num">{brl(i.total)}</td>
          <td><button className="pequeno perigo" onClick={() => tentar(() => api(`/carrinho/itens/${i.id}`, { method: 'DELETE' }), setErro, recarregar)}>Remover</button></td></tr>)}</tbody></table>
        {c.itens.length === 0 && <div className="vazio">Carrinho vazio. <Link to={`${B}/catalogo`}>Ver catálogo</Link></div>}</div>
      {c.itens.length > 0 && <>
        <div className="form">
          <label>Cupom<input value={cupom} onChange={e => setCupom(e.target.value)} placeholder={c.cupom ?? ''} /></label>
          <div className="botoes"><button onClick={() => tentar(() => api('/carrinho/cupom', { body: { codigo: cupom || null } }), setErro, recarregar)}>Aplicar cupom</button></div>
          <label className="span2">Endereço de entrega<select value={c.endereco_entrega.id ?? ''} onChange={e => tentar(() => api('/carrinho/entrega', { body: { endereco_entrega_id: e.target.value ? Number(e.target.value) : null } }), setErro, recarregar)}>
            <option value="">Endereço do cadastro</option>
            {cad?.enderecos.filter((e: any) => e.tipo === 'ENTREGA').map((e: any) => <option key={e.id} value={e.id}>{e.descricao ?? e.rua}, {e.numero} — {e.cidade}/{e.uf}</option>)}</select></label>
        </div>
        <div className="cards">
          <div className="card kpi"><span>Subtotal</span><strong>{brl(c.subtotal)}</strong></div>
          <div className="card kpi"><span>Desconto{c.cupom ? ` (${c.cupom})` : ''}</span><strong>{brl(c.desconto)}</strong></div>
          <div className="card kpi"><span>Frete estimado</span><strong>{c.frete_estimado ? brl(c.frete_estimado.valor) : 'a calcular'}</strong>{c.frete_estimado && <small>{c.frete_estimado.prazo_dias} dia(s) · {c.frete_estimado.transportadora}</small>}</div>
          <div className="card kpi"><span>Tributos estimados</span><strong>{c.tributos_estimados ? `${num(c.tributos_estimados.carga_percentual)}%` : '—'}</strong></div>
          <div className="card kpi"><span>Total</span><strong>{brl(c.total)}</strong></div>
        </div>
        <h3>Checkout e pagamento</h3>
        <div className="form">
          <label>Condição<select value={chk.condicao_pagamento_id} onChange={e => setChk({ ...chk, condicao_pagamento_id: e.target.value })}><option value="">Selecione…</option>{condicoes.map(x => <option key={x.id} value={x.id}>{x.descricao}</option>)}</select></label>
          <label>Forma de pagamento<select value={chk.forma_pagamento} onChange={e => setChk({ ...chk, forma_pagamento: e.target.value })}><option value="BOLETO">Boleto</option><option value="PIX">Pix</option>{meios?.cartao && <option value="CARTAO">Cartão de crédito</option>}</select></label>
          {chk.forma_pagamento === 'CARTAO' && meios?.cartao && <><label>Token do cartão<input value={chk.token_pagamento} onChange={e => setChk({ ...chk, token_pagamento: e.target.value })} placeholder={`gerado pelo SDK ${meios.cartao_provedor === 'ASAAS' ? 'do Asaas' : 'do Mercado Pago'}`} /></label>
            {meios.cartao_provedor === 'MERCADO_PAGO' && <label>Bandeira<input value={chk.bandeira} onChange={e => setChk({ ...chk, bandeira: e.target.value })} placeholder="visa, master…" /></label>}
            <label>Parcelas<input type="number" min={1} max={meios.parcelas_maximas} value={chk.parcelas} onChange={e => setChk({ ...chk, parcelas: Number(e.target.value) })} /></label></>}
          <label className="span4">Observação<input value={chk.observacao} onChange={e => setChk({ ...chk, observacao: e.target.value })} /></label>
          <label className="check span4"><input type="checkbox" checked={chk.termos_aceitos} onChange={e => setChk({ ...chk, termos_aceitos: e.target.checked })} /> Li e aceito os termos de compra, troca e devolução</label>
        </div>
        <div className="botoes"><button className="primario" onClick={finalizar}>Finalizar pedido</button></div>
      </>}
    </>
  )
}

function InstrucoesPagamento({ p }: { p: any }) {
  return (
    <div className="card">
      <p>Pagamento <Situacao s={p.status} /> · {p.forma}{p.parcelas > 1 ? ` em ${p.parcelas}x` : ''} · {brl(p.valor)}</p>
      {p.pix_copia_cola && p.status === 'PENDENTE' && <label className="span4">Pix copia e cola{p.pix_expira_em ? ` (vale até ${dataHora(p.pix_expira_em)})` : ''}<input readOnly value={p.pix_copia_cola} onFocus={e => e.target.select()} /></label>}
      {p.linha_digitavel && p.status === 'PENDENTE' && <label className="span4">Linha digitável do boleto (vence {dataBR(p.boleto_vencimento)})<input readOnly value={p.linha_digitavel} onFocus={e => e.target.select()} /></label>}
      {p.cartao && <p className="muted">Cartão {p.cartao.bandeira ?? ''} final {p.cartao.final ?? '—'}{p.status === 'PENDENTE' ? ' · em análise pela operadora' : ''}</p>}
    </div>
  )
}

function PagamentoDoPedido({ r, abrir }: { r: any; abrir: () => void }) {
  return (
    <>
      <div className="topo"><h1>Pedido {r.pedido} recebido</h1></div>
      <InstrucoesPagamento p={r.pagamento} />
      <div className="botoes"><button className="primario" onClick={abrir}>Ver meus pedidos</button></div>
    </>
  )
}

// ---- pedidos e notas (ERP-0297) ---------------------------------------------------------------
function TabelaPedidos({ pedidos, abrir }: { pedidos: any[]; abrir?: (id: number) => void }) {
  return (
    <div className="tabela"><table><thead><tr><th>Pedido</th><th>Data</th><th className="num">Valor</th><th>Comercial</th><th>Pagamento</th><th>Entrega</th><th>NF-e</th></tr></thead>
      <tbody>{pedidos.map(p => <tr key={p.id} className={abrir ? 'clicavel' : ''} onClick={() => abrir?.(p.id)}><td>{p.pedido}</td><td>{dataBR(p.data_compra)}</td>
        <td className="num">{brl(p.valor_total)}</td><td><Situacao s={p.status_comercial} /></td><td><Situacao s={p.status_pagamento} /></td><td><Situacao s={p.status_entrega} /></td>
        <td>{p.nfe_vinculada.map((n: any) => n.numero).join(', ') || '—'}</td></tr>)}</tbody></table>
      {pedidos.length === 0 && <div className="vazio">Nenhum pedido.</div>}</div>
  )
}

function Pedidos() {
  const [aba, setAba] = useState<'pedidos' | 'notas'>('pedidos')
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/pedidos', [])
  const [notas] = useCarregar<any[]>('/notas', [])
  const [det, setDet] = useState<any | null>(null)
  const abrir = (id: number) => tentar(async () => setDet(await api(`/pedidos/${id}`)), setErro)
  const cancelar = async () => {
    const motivo = await pedirTexto('Motivo do cancelamento')
    if (motivo) tentar(async () => setDet(await api(`/pedidos/${det.id}/cancelar`, { body: { motivo } })), setErro, recarregar)
  }
  return (
    <>
      <div className="topo"><h1>Meus pedidos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas"><button className={aba === 'pedidos' ? 'ativa' : ''} onClick={() => setAba('pedidos')}>Pedidos</button><button className={aba === 'notas' ? 'ativa' : ''} onClick={() => setAba('notas')}>Notas fiscais</button></div>
      {aba === 'pedidos' ? <TabelaPedidos pedidos={lista} abrir={abrir} /> : (
        <div className="tabela"><table><thead><tr><th>NF-e</th><th>Emissão</th><th>Chave</th><th className="num">Valor</th><th>SEFAZ</th><th /></tr></thead>
          <tbody>{notas.map(n => <tr key={n.id}><td>{n.numero}/{n.serie}</td><td>{dataBR(n.emissao)}</td><td className="muted">{n.chave}</td><td className="num">{brl(n.valor_total)}</td><td><Situacao s={n.status_nfe} /></td>
            <td className="botoes" style={{ marginTop: 0 }}><button className="pequeno" onClick={() => tentar(() => baixar(`/notas/${n.id}/danfe`, `danfe-${n.numero}.pdf`), setErro)}>DANFE</button>
              {n.tem_xml && <button className="pequeno" onClick={() => tentar(() => baixar(`/notas/${n.id}/xml`, `${n.chave}.xml`), setErro)}>XML</button>}</td></tr>)}</tbody></table>
          {notas.length === 0 && <div className="vazio">Nenhuma nota fiscal.</div>}</div>)}
      {det && <Modal titulo={`Pedido ${det.pedido}`} largo onFechar={() => setDet(null)}>
        <p>Comercial <Situacao s={det.status_comercial} /> · Pagamento <Situacao s={det.status_pagamento} /> · Entrega <Situacao s={det.status_entrega} />{det.antifraude === 'REVISAO' && <> · <span className="alerta">em análise</span></>}</p>
        <p className="muted">Entrega: {det.endereco_entrega ?? '—'} · Rastreio: {det.rastreamento.join(', ') || '—'}</p>
        {det.pagamento && <InstrucoesPagamento p={det.pagamento} />}
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Produto</th><th className="num">Qtd</th><th className="num">Faturado</th><th className="num">Valor</th><th>Prazo</th></tr></thead>
          <tbody>{det.itens.map((i: any) => <tr key={i.id}><td>{i.sku}</td><td>{i.descricao}</td><td className="num">{num(i.qtd, 0)}</td><td className="num">{num(i.atendida, 0)}</td><td className="num">{brl(i.valor)}</td><td>{dataBR(i.prazo)}</td></tr>)}</tbody></table></div>
        <div className="botoes">{det.pode_cancelar && <button className="perigo" onClick={cancelar}>Cancelar pedido</button>}</div>
      </Modal>}
    </>
  )
}

// ---- pagamentos e faturas (ERP-0299) -------------------------------------------------------------
function Pagamentos() {
  const [situacao, setSituacao] = useState('ABERTOS')
  const [d, recarregar, erro, setErro] = useCarregar<any>(`/titulos?situacao=${situacao}`, null)
  const [via, setVia] = useState<any | null>(null)
  const acao = (id: number, qual: 'segunda-via' | 'pix') => tentar(async () => { setVia(await api(`/titulos/${id}/${qual}`, { method: 'POST' })); recarregar() }, setErro)
  return (
    <>
      <div className="topo"><h1>Meus pagamentos e faturas</h1>{d && <span>Créditos disponíveis: <strong>{brl(d.creditos_disponiveis)}</strong></span>}</div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={situacao} onChange={e => setSituacao(e.target.value)}><option value="ABERTOS">Em aberto</option><option value="PAGOS">Pagos</option><option value="TODOS">Todos</option></select></div>
      <div className="tabela"><table><thead><tr><th>Título</th><th>Vencimento</th><th className="num">Valor original</th><th className="num">Saldo</th><th>Situação</th><th>Pagamentos</th><th /></tr></thead>
        <tbody>{d?.titulos.map((t: any) => <tr key={t.id} className={t.vencido ? 'alerta' : ''}><td>{t.titulo}</td><td>{dataBR(t.vencimento)}</td><td className="num">{brl(t.valor_original)}</td><td className="num">{brl(t.saldo)}</td>
          <td><Situacao s={t.vencido ? 'VENCIDO' : t.status} /></td><td>{t.alocacoes.map((a: any) => `${dataBR(a.data)} ${brl(a.valor)}`).join(' · ') || '—'}</td>
          <td className="botoes" style={{ marginTop: 0 }}>{['ABERTO', 'PARCIAL'].includes(t.status) && <><button className="pequeno" onClick={() => acao(t.id, 'segunda-via')}>2ª via boleto</button><button className="pequeno" onClick={() => acao(t.id, 'pix')}>Pix</button></>}</td></tr>)}</tbody></table>
        {d && d.titulos.length === 0 && <div className="vazio">Nenhum título.</div>}</div>
      {via && <Modal titulo={`Título ${via.titulo}`} onFechar={() => setVia(null)}>
        <p>Vencimento {dataBR(via.vencimento)} · saldo {brl(via.saldo)}</p>
        {via.codigo_boleto && <label className="span4">Linha digitável<input readOnly value={via.codigo_boleto} onFocus={e => e.target.select()} /></label>}
        {via.qr_pix && <label className="span4">Pix copia e cola<textarea readOnly value={via.qr_pix} onFocus={e => e.target.select()} /></label>}
      </Modal>}
    </>
  )
}

// ---- agenda de entrega (V10-LOG-02, claude-2) ----------------------------------------------
function AgendaEntregas() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/agenda-entregas', [])
  const [resp, setResp] = useState<any | null>(null)
  const enviar = (a: any, body: any) => tentar(() => api(`/agenda-entregas/${a.id}/responder`, { body }), setErro, () => { setResp(null); recarregar() })
  return (
    <>
      <div className="topo"><h1>Agenda de entrega</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Data</th><th>Janela</th><th>Situação</th><th>Quem recebe</th><th></th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id}><td>{dataBR(a.data)}</td><td>{a.slot_inicio}–{a.slot_fim}</td><td>{a.status.replace(/_/g, ' ')}</td><td>{a.responsavel_recebimento ?? '—'}</td>
          <td>{a.pode_responder && <button className="primario" onClick={() => setResp({ a, responsavel: '', janela: '' })}>Responder</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma entrega agendada.</div>}</div>
      {resp && <Modal titulo={`Entrega de ${dataBR(resp.a.data)}, ${resp.a.slot_inicio}–${resp.a.slot_fim}`} onFechar={() => setResp(null)}>
        <div className="form">
          <label className="span2">Quem vai receber no local<input value={resp.responsavel} onChange={e => setResp({ ...resp, responsavel: e.target.value })} /></label>
          <label className="span2">Ou prefiro outra janela<input value={resp.janela} onChange={e => setResp({ ...resp, janela: e.target.value })} placeholder="Ex.: semana que vem, de manhã" /></label></div>
        <div className="botoes"><button className="primario" onClick={() => enviar(resp.a, { acao: 'CONFIRMAR', responsavel_recebimento: resp.responsavel })}>Confirmar a data</button>
          <button onClick={() => enviar(resp.a, { acao: 'OUTRA_JANELA', janela_sugerida: resp.janela })}>Pedir outra janela</button></div>
      </Modal>}
    </>
  )
}

// ---- entregas (ERP-0300) --------------------------------------------------------------------
function Entregas() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/entregas', [])
  const [det, setDet] = useState<any | null>(null)
  const [reag, setReag] = useState({ data: '', motivo: '' })
  const [ok, setOk] = useState('')
  return (
    <>
      <div className="topo"><h1>Minhas entregas</h1></div>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="aviso">{ok}</div>}
      <div className="tabela"><table><thead><tr><th>Rastreio</th><th>Pedido</th><th>Transportadora</th><th>Previsão</th><th>Último evento</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className="clicavel" onClick={() => tentar(async () => setDet(await api(`/entregas/${e.id}`)), setErro)}><td>{e.rastreio}</td><td>{e.pedido_id ?? '—'}</td><td>{e.transportadora}</td>
          <td>{dataBR(e.data_prevista)}</td><td>{e.ultimo_evento ?? '—'}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma entrega.</div>}</div>
      {det && <Modal titulo={`Entrega ${det.rastreio}`} largo onFechar={() => setDet(null)}>
        <h3>Eventos de rastreio</h3>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Local</th><th>Ocorrência</th></tr></thead>
          <tbody>{det.eventos.map((e: any, i: number) => <tr key={i}><td>{dataHora(e.data)}</td><td>{e.local}</td><td>{e.ocorrencia}</td></tr>)}</tbody></table>
          {det.eventos.length === 0 && <div className="vazio">Sem eventos ainda.</div>}</div>
        {det.comprovante_entrega && <p>Recebido por {det.comprovante_entrega.recebedor} em {dataHora(det.comprovante_entrega.data)} · comprovante {det.comprovante_entrega.integro ? 'íntegro' : 'com divergência'}</p>}
        {det.reagendamento_permitido && <div className="form">
          <label>Nova data<input type="date" value={reag.data} onChange={e => setReag({ ...reag, data: e.target.value })} /></label>
          <label className="span3">Motivo<input value={reag.motivo} onChange={e => setReag({ ...reag, motivo: e.target.value })} /></label>
          <div className="botoes"><button className="primario" onClick={() => tentar(async () => { const r = await api(`/entregas/${det.id}/reagendar`, { body: reag }); setOk(`Pedido de reagendamento registrado no chamado #${r.codigo}`); setDet(null) }, setErro, recarregar)}>Pedir reagendamento</button></div>
        </div>}
      </Modal>}
    </>
  )
}

// ---- devoluções (ERP-0298) --------------------------------------------------------------------
function Devolucoes() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/devolucoes', [])
  const [notas] = useCarregar<any[]>('/notas', [])
  const [nova, setNova] = useState<any | null>(null)
  const nota = notas.find(n => n.id === nova?.movimento_id)
  const enviar = () => tentar(() => api('/devolucoes', { body: {
    movimento_id: nova.movimento_id, condicao_produto: nova.condicao_produto, forma_reembolso: nova.forma_reembolso, motivo: nova.motivo,
    fotos: nova.fotos ? nova.fotos.split('\n').filter(Boolean) : [],
    itens: Object.entries(nova.qtd).filter(([, q]) => Number(q) > 0).map(([id, q]) => ({ movimento_item_id: Number(id), quantidade: Number(q), motivo: nova.motivo })) } }),
  setErro, () => { setNova(null); recarregar() })
  return (
    <>
      <div className="topo"><h1>Solicitações de devolução</h1><button className="primario" onClick={() => setNova({ movimento_id: null, condicao_produto: 'AVARIADO', forma_reembolso: 'CREDITO', motivo: '', fotos: '', qtd: {} })}>Nova solicitação</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Nota</th><th>Itens</th><th>Condição</th><th>Reembolso</th><th>Situação</th><th>Parecer</th><th /></tr></thead>
        <tbody>{lista.map(d => <tr key={d.id}><td>{d.id}</td><td>{d.nota}</td><td>{d.itens.map((i: any) => `${i.sku} × ${num(i.qtd, 0)}${i.resultado_inspecao ? ` (${i.resultado_inspecao})` : ''}`).join('; ')}</td>
          <td>{d.condicao_produto}</td><td>{d.forma_reembolso}</td><td><Situacao s={d.status} /></td><td>{d.parecer ?? '—'}</td>
          <td>{d.status === 'SOLICITADA' && <button className="pequeno perigo" onClick={async () => (await confirmar('Cancelar a solicitação?')) && tentar(() => api(`/devolucoes/${d.id}/cancelar`, { method: 'POST' }), setErro, recarregar)}>Cancelar</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma solicitação.</div>}</div>
      {nova && <Modal titulo="Solicitar devolução" largo onFechar={() => setNova(null)}>
        <div className="form">
          <label className="span2">Pedido/nota de origem<select value={nova.movimento_id ?? ''} onChange={e => setNova({ ...nova, movimento_id: Number(e.target.value) || null, qtd: {} })}><option value="">Selecione…</option>{notas.map(n => <option key={n.id} value={n.id}>NF {n.numero} de {dataBR(n.emissao)} — {brl(n.valor_total)}</option>)}</select></label>
          <label>Condição do produto<select value={nova.condicao_produto} onChange={e => setNova({ ...nova, condicao_produto: e.target.value })}>{['LACRADO', 'ABERTO', 'USADO', 'AVARIADO'].map(x => <option key={x}>{x}</option>)}</select></label>
          <label>Reembolso preferido<select value={nova.forma_reembolso} onChange={e => setNova({ ...nova, forma_reembolso: e.target.value })}><option value="CREDITO">Crédito</option><option value="ESTORNO">Estorno</option><option value="TROCA">Troca</option></select></label>
          <label className="span4">Motivo<textarea value={nova.motivo} onChange={e => setNova({ ...nova, motivo: e.target.value })} /></label>
          <label className="span4">Fotos (uma URL por linha)<textarea value={nova.fotos} onChange={e => setNova({ ...nova, fotos: e.target.value })} /></label>
        </div>
        {nota && <div className="tabela"><table><thead><tr><th>SKU</th><th>Produto</th><th className="num">Comprado</th><th className="num">Devolvido</th><th className="num">Devolver</th></tr></thead>
          <tbody>{nota.itens.map((i: any) => <tr key={i.id}><td>{i.sku}</td><td>{i.descricao}</td><td className="num">{num(i.quantidade, 0)}</td><td className="num">{num(i.devolvida, 0)}</td>
            <td className="num"><input type="number" min={0} style={{ width: 80 }} value={nova.qtd[i.id] ?? ''} onChange={e => setNova({ ...nova, qtd: { ...nova.qtd, [i.id]: e.target.value } })} /></td></tr>)}</tbody></table></div>}
        <div className="botoes"><button className="primario" onClick={enviar}>Enviar</button></div>
      </Modal>}
    </>
  )
}

// ---- atendimento: chamados (ERP-0290) ---------------------------------------------------------------
function Chamados() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/chamados', [])
  const [det, setDet] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const [texto, setTexto] = useState('')
  const abrir = (id: number) => tentar(async () => setDet(await api(`/chamados/${id}`)), setErro)
  const agir = (caminho: string, body: unknown) => tentar(async () => { setDet(await api(`/chamados/${det.id}/${caminho}`, { body })); setTexto(''); recarregar() }, setErro)
  return (
    <>
      <div className="topo"><h1>Atendimento</h1><button className="primario" onClick={() => setNovo({ assunto: '', descricao: '', prioridade: 'MEDIA', numero_serie: '', contato: '' })}>Abrir chamado</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Assunto</th><th>Prioridade</th><th>Situação</th><th>Atualização</th><th>Previsão de solução</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className="clicavel" onClick={() => abrir(c.id)}><td>#{c.codigo}</td><td>{c.assunto}{c.aguardando_voce && <strong className="alerta"> · aguarda você</strong>}</td>
          <td>{c.prioridade}</td><td><Situacao s={c.status} /></td><td>{dataHora(c.atualizacao)}</td><td>{dataHora(c.prazo_resolucao)}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum chamado.</div>}</div>
      {det && <Modal titulo={`Chamado #${det.codigo} — ${det.assunto}`} largo onFechar={() => setDet(null)}>
        <p><Situacao s={det.status} /> · previsão {dataHora(det.prazo_resolucao)}</p>
        <p className="muted">{det.descricao}</p>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Quem</th><th>Registro</th></tr></thead>
          <tbody>{det.eventos.map((e: any, i: number) => <tr key={i}><td>{dataHora(e.data)}</td><td>{e.responsavel}</td><td>{e.resumo}</td></tr>)}</tbody></table></div>
        {!['ENCERRADO', 'CANCELADO'].includes(det.status) && <div className="form">
          <label className="span4">Mensagem<textarea value={texto} onChange={e => setTexto(e.target.value)} /></label></div>}
        <div className="botoes">
          {!['ENCERRADO', 'CANCELADO'].includes(det.status) && <button className="primario" onClick={() => agir('mensagens', { texto })}>Enviar mensagem</button>}
          {det.status === 'RESOLVIDO' && <><button onClick={() => agir('solucao', { aceita: true })}>Confirmar solução</button>
            <button className="perigo" onClick={() => agir('solucao', { aceita: false, observacao: texto })}>Não resolveu (reabrir)</button></>}
        </div>
      </Modal>}
      {novo && <Modal titulo="Abrir chamado" onFechar={() => setNovo(null)}>
        <div className="form">
          <label className="span4">Assunto<input value={novo.assunto} onChange={e => setNovo({ ...novo, assunto: e.target.value })} /></label>
          <label className="span4">Descrição<textarea value={novo.descricao} onChange={e => setNovo({ ...novo, descricao: e.target.value })} /></label>
          <label>Prioridade<select value={novo.prioridade} onChange={e => setNovo({ ...novo, prioridade: e.target.value })}>{['CRITICA', 'ALTA', 'MEDIA', 'BAIXA'].map(p => <option key={p}>{p}</option>)}</select></label>
          <label>Número de série<input value={novo.numero_serie} onChange={e => setNovo({ ...novo, numero_serie: e.target.value })} /></label>
          <label className="span2">Contato<input value={novo.contato} onChange={e => setNovo({ ...novo, contato: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/chamados', { body: { ...novo, numero_serie: novo.numero_serie || null, contato: novo.contato || null } }), setErro, () => { setNovo(null); recarregar() })}>Enviar</button></div>
      </Modal>}
    </>
  )
}

// ---- avaliações (ERP-0301) --------------------------------------------------------------------
function Avaliacoes() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/avaliacoes', [])
  const [pedidos] = useCarregar<any[]>('/pedidos', [])
  const [chamados] = useCarregar<any[]>('/chamados', [])
  const [nova, setNova] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Avaliações</h1><button className="primario" onClick={() => setNova({ ref: '', nota: 5, comentario: '', categoria_problema: '', contato_preferido: 'EMAIL' })}>Avaliar</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Referência</th><th>Nota</th><th>Comentário</th><th>Situação</th><th>Respostas</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id}><td>{a.movimento_id ? `Pedido ${a.movimento_id}` : `Chamado ${a.chamado_id}`}</td><td>{'★'.repeat(a.nota)}</td><td>{a.comentario ?? '—'}</td><td><Situacao s={a.status} /></td>
          <td>{a.respostas.map((r: any) => `${r.responsavel}: ${r.mensagem}`).join(' · ') || '—'}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma avaliação.</div>}</div>
      {nova && <Modal titulo="Avaliar pedido ou atendimento" onFechar={() => setNova(null)}>
        <div className="form">
          <label className="span2">Pedido/serviço<select value={nova.ref} onChange={e => setNova({ ...nova, ref: e.target.value })}><option value="">Selecione…</option>
            {pedidos.map(p => <option key={`p${p.id}`} value={`p${p.id}`}>Pedido {p.pedido}</option>)}
            {chamados.filter(c => ['RESOLVIDO', 'ENCERRADO'].includes(c.status)).map(c => <option key={`c${c.id}`} value={`c${c.id}`}>Chamado #{c.codigo}</option>)}</select></label>
          <label>Nota<select value={nova.nota} onChange={e => setNova({ ...nova, nota: Number(e.target.value) })}>{[5, 4, 3, 2, 1].map(n => <option key={n} value={n}>{n}</option>)}</select></label>
          <label>Categoria do problema<select value={nova.categoria_problema} onChange={e => setNova({ ...nova, categoria_problema: e.target.value })}><option value="">—</option>{['PRODUTO', 'ENTREGA', 'ATENDIMENTO', 'COBRANCA', 'OUTRO'].map(x => <option key={x}>{x}</option>)}</select></label>
          <label className="span4">Comentário<textarea value={nova.comentario} onChange={e => setNova({ ...nova, comentario: e.target.value })} /></label>
          <label>Contato preferido<select value={nova.contato_preferido} onChange={e => setNova({ ...nova, contato_preferido: e.target.value })}>{['EMAIL', 'TELEFONE', 'WHATSAPP'].map(x => <option key={x}>{x}</option>)}</select></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/avaliacoes', { body: {
          movimento_id: nova.ref.startsWith('p') ? Number(nova.ref.slice(1)) : null, chamado_id: nova.ref.startsWith('c') ? Number(nova.ref.slice(1)) : null,
          nota: nova.nota, comentario: nova.comentario || null, categoria_problema: nova.categoria_problema || null, contato_preferido: nova.contato_preferido } }), setErro, () => { setNova(null); recarregar() })}>Enviar</button></div>
      </Modal>}
    </>
  )
}

// ---- cadastro (ERP-0292) ------------------------------------------------------------------------
const ENDERECO_VAZIO = { tipo: 'ENTREGA', descricao: '', cep: '', logradouro: '', numero: '', complemento: '', bairro: '', cidade: '', uf: '', principal: false }

function Cadastro() {
  const [c, recarregar, erro, setErro] = useCarregar<any>('/cadastro', null)
  const [contato, setContato] = useState<any | null>(null)
  const [end, setEnd] = useState<any | null>(null)
  const [alt, setAlt] = useState<any | null>(null)
  useEffect(() => { if (c) setContato({ email: c.email ?? '', telefone: c.telefone ?? '', consentimento_marketing: c.consentimentos.marketing }) }, [c])
  if (!c || !contato) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const salvarEnd = () => tentar(() => api(end.id ? `/cadastro/enderecos/${end.id}` : '/cadastro/enderecos', { method: end.id ? 'PUT' : 'POST', body: { ...end, id: undefined, cep: end.cep || null } }), setErro, () => { setEnd(null); recarregar() })
  return (
    <>
      <div className="topo"><h1>Meu cadastro</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label>Tipo<input readOnly value={c.tipo_pessoa === 'J' ? 'Pessoa jurídica' : 'Pessoa física'} /></label>
        <label className="span2">Nome/razão social<input readOnly value={c.nome_completo_razao} /></label>
        <label>CPF/CNPJ<input readOnly value={c.cpf_cnpj} /></label>
        <label className="span2">E-mail<input value={contato.email} onChange={e => setContato({ ...contato, email: e.target.value })} /></label>
        <label>Telefone<input value={contato.telefone} onChange={e => setContato({ ...contato, telefone: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={contato.consentimento_marketing} onChange={e => setContato({ ...contato, consentimento_marketing: e.target.checked })} /> Aceito receber ofertas</label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/cadastro', { method: 'PUT', body: { ...contato, email: contato.email || null } }), setErro, recarregar)}>Salvar contato</button>
        <button onClick={() => setAlt({ nome: c.nome_completo_razao, inscricao_estadual: c.inscricao_estadual ?? '', ...c.endereco_fiscal, justificativa: '' })} disabled={c.alteracoes_pendentes.length > 0}>
          {c.alteracoes_pendentes.length ? 'Alteração fiscal em análise' : 'Pedir alteração de dados fiscais'}</button></div>
      <h3>Endereço fiscal</h3>
      <p>{[c.endereco_fiscal.logradouro, c.endereco_fiscal.numero, c.endereco_fiscal.bairro, `${c.endereco_fiscal.cidade}/${c.endereco_fiscal.uf}`, c.endereco_fiscal.cep].filter(Boolean).join(', ')}</p>
      <h3>Perfil de crédito</h3>
      <p>Limite {brl(c.perfil_credito.limite)} · em aberto {brl(c.perfil_credito.em_aberto)} · disponível {brl(c.perfil_credito.disponivel)}{c.perfil_credito.bloqueado && <strong className="alerta"> · bloqueado</strong>}</p>
      <div className="topo"><h3>Endereços</h3><button className="pequeno" onClick={() => setEnd({ ...ENDERECO_VAZIO })}>Novo endereço</button></div>
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>CEP</th><th>Rua</th><th>Número</th><th>Cidade</th><th>UF</th><th /></tr></thead>
        <tbody>{c.enderecos.map((e: any) => <tr key={e.id}><td>{e.tipo}{e.principal ? ' (principal)' : ''}</td><td>{e.cep}</td><td>{e.rua}</td><td>{e.numero}</td><td>{e.cidade}</td><td>{e.uf}</td>
          <td className="botoes" style={{ marginTop: 0 }}><button className="pequeno" onClick={() => setEnd({ ...ENDERECO_VAZIO, ...e, logradouro: e.rua, cep: e.cep ?? '', numero: e.numero ?? '', complemento: e.complemento ?? '', bairro: e.bairro ?? '', descricao: e.descricao ?? '' })}>Alterar</button>
            <button className="pequeno perigo" onClick={async () => (await confirmar('Remover endereço?')) && tentar(() => api(`/cadastro/enderecos/${e.id}`, { method: 'DELETE' }), setErro, recarregar)}>Remover</button></td></tr>)}</tbody></table>
        {c.enderecos.length === 0 && <div className="vazio">Sem endereços adicionais: usamos o endereço do cadastro.</div>}</div>
      {end && <Modal titulo="Endereço" onFechar={() => setEnd(null)}>
        <div className="form">
          <label>Tipo<select value={end.tipo} onChange={e => setEnd({ ...end, tipo: e.target.value })}><option value="ENTREGA">Entrega</option><option value="COBRANCA">Cobrança</option></select></label>
          <label>Descrição<input value={end.descricao} onChange={e => setEnd({ ...end, descricao: e.target.value })} /></label>
          {(['cep', 'logradouro', 'numero', 'complemento', 'bairro', 'cidade', 'uf'] as const).map(k => <label key={k}>{k === 'logradouro' ? 'Rua' : k[0].toUpperCase() + k.slice(1)}<input value={end[k]} onChange={e => { const v = e.target.value; setEnd({ ...end, [k]: v }); if (k === 'cep') preencherPeloCep(v, setEnd) }} /></label>)}
          <label className="check"><input type="checkbox" checked={end.principal} onChange={e => setEnd({ ...end, principal: e.target.checked })} /> Principal</label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvarEnd}>Salvar</button></div>
      </Modal>}
      {alt && <Modal titulo="Alteração de dados fiscais (passa por análise)" onFechar={() => setAlt(null)}>
        <div className="form">
          {(['nome', 'inscricao_estadual', 'cep', 'logradouro', 'numero', 'complemento', 'bairro', 'cidade', 'uf'] as const).map(k => <label key={k} className={k === 'nome' ? 'span2' : ''}>{k.replace('_', ' ')}<input value={alt[k] ?? ''} onChange={e => { const v = e.target.value; setAlt({ ...alt, [k]: v }); if (k === 'cep') preencherPeloCep(v, setAlt) }} /></label>)}
          <label className="span4">Justificativa<input value={alt.justificativa} onChange={e => setAlt({ ...alt, justificativa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/cadastro/alteracoes', { body: Object.fromEntries(Object.entries(alt).filter(([k]) => k !== 'codigo_ibge').map(([k, v]) => [k, v || null])) }), setErro, () => { setAlt(null); recarregar() })}>Enviar para análise</button></div>
      </Modal>}
    </>
  )
}

// ---- autocadastro público (ERP-0292) -------------------------------------------------------------
function Autocadastro() {
  const [f, setF] = useState<any>({ tipo_pessoa: 'F', nome: '', cpf_cnpj: '', email: '', telefone: '', inscricao_estadual: '', cep: '', logradouro: '', numero: '', complemento: '', bairro: '', cidade: '', uf: '', termos_aceitos: false, consentimento_marketing: false })
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const campos: [string, string][] = [['nome', 'Nome completo/razão social'], ['cpf_cnpj', 'CPF/CNPJ'], ['email', 'E-mail'], ['telefone', 'Telefone'], ['inscricao_estadual', 'Inscrição estadual'],
    ['cep', 'CEP'], ['logradouro', 'Rua'], ['numero', 'Número'], ['complemento', 'Complemento'], ['bairro', 'Bairro'], ['cidade', 'Cidade'], ['uf', 'UF']]
  return (
    <div className="login"><div className="card" style={{ maxWidth: 720 }}>
      <h1>Cadastre-se</h1>
      {erro && <div className="erro">{erro}</div>}
      {ok ? <><div className="aviso">{ok}</div><Link to={`${B}/login`}>Voltar ao login</Link></> : <>
        <div className="form">
          <label>Tipo<select value={f.tipo_pessoa} onChange={e => setF({ ...f, tipo_pessoa: e.target.value })}><option value="F">Pessoa física</option><option value="J">Pessoa jurídica</option></select></label>
          {campos.map(([k, rot]) => <label key={k} className={k === 'nome' || k === 'logradouro' ? 'span2' : ''}>{rot}<input value={f[k]} onChange={e => { const v = e.target.value; setF({ ...f, [k]: v }); if (k === 'cep') preencherPeloCep(v, setF) }} /></label>)}
          <label className="check span4"><input type="checkbox" checked={f.termos_aceitos} onChange={e => setF({ ...f, termos_aceitos: e.target.checked })} /> Aceito os termos de uso e a política de privacidade</label>
          <label className="check span4"><input type="checkbox" checked={f.consentimento_marketing} onChange={e => setF({ ...f, consentimento_marketing: e.target.checked })} /> Aceito receber comunicações de ofertas</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
          const r = await api('/auth/cadastro', { body: Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v === '' ? null : v])) })
          setOk(r.mensagem)
        }, setErro)}>Enviar cadastro</button><Link to={`${B}/login`}>Já tenho acesso</Link></div>
      </>}
    </div></div>
  )
}

// claude-2 — V10-COM-06: marcos de prazo por item, com a origem da informação, e ciência de mudança de data
function Prazos() {
  const [d, recarregar, erro, setErro] = useCarregar<any>('/marcos', { marcos: [], avisos: [] })
  const [resp, setResp] = useState<any | null>(null)
  const pendentes = d.avisos.filter((a: any) => a.estado === 'PENDENTE')
  return (
    <>
      <div className="topo"><h1>Prazos prometidos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {pendentes.map((a: any) => <div key={a.id} className="alerta">
        O prazo mudou de {a.data_anterior ? dataBR(a.data_anterior) : '—'} para <strong>{a.data_nova ? dataBR(a.data_nova) : '—'}</strong>. {a.origem}: {a.motivo}
        <div className="botoes"><button className="pequeno primario" onClick={() => setResp({ id: a.id, decisao: 'CONCORDO', resposta: '' })}>Responder</button></div></div>)}
      <div className="tabela"><table><thead><tr><th>Formalização</th><th>Produto</th><th className="num">Qtd.</th><th>Data prometida</th><th>Origem da informação</th></tr></thead>
        <tbody>{d.marcos.map((m: any) => <tr key={m.promessa_id}><td>{m.formalizacao}</td><td>{m.produto ?? m.produto_id}</td><td className="num">{num(m.quantidade, 2)}</td><td>{dataBR(m.data_prometida)} (v{m.versao})</td><td>{m.origem}</td></tr>)}</tbody></table>
        {d.marcos.length === 0 && <div className="vazio">Nenhum prazo prometido por item ainda.</div>}</div>
      <h3>Avisos anteriores</h3>
      <div className="tabela"><table><thead><tr><th>Antes</th><th>Agora</th><th>Motivo</th><th>Situação</th></tr></thead>
        <tbody>{d.avisos.map((a: any) => <tr key={a.id}><td>{a.data_anterior ? dataBR(a.data_anterior) : '—'}</td><td>{a.data_nova ? dataBR(a.data_nova) : '—'}</td><td>{a.origem} — {a.motivo}</td><td><Situacao s={a.estado} /></td></tr>)}</tbody></table></div>
      {resp && <Modal titulo="Sua resposta ao novo prazo" onFechar={() => setResp(null)} estreito>
        <div className="form">
          <label className="span4">Decisão<select value={resp.decisao} onChange={e => setResp({ ...resp, decisao: e.target.value })}><option value="CIENTE">Estou ciente</option><option value="CONCORDO">Concordo com o novo prazo</option><option value="DISCORDO">Não concordo</option></select></label>
          <label className="span4">Comentário (obrigatório se não concordar)<textarea value={resp.resposta} onChange={e => setResp({ ...resp, resposta: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/marcos/avisos/${resp.id}/ciencia`, { body: { decisao: resp.decisao, resposta: resp.resposta || null } }), setErro, () => { setResp(null); recarregar() })}>Enviar resposta</button></div>
      </Modal>}
    </>
  )
}

function Protegido({ children }: { children: React.ReactNode }) {
  const cfg = useConfigPortal() // claude-2
  if (!tokenPortal('cliente')) return <Navigate to={`${B}/login`} replace />
  const itens = cfg?.loja_ativa === false ? ITENS.filter(([r]) => !SO_LOJA.includes(r)) : ITENS // claude-2
  return <MolduraCliente itens={itens}>{children}</MolduraCliente> // claude-2 — topo com a marca, menu curto e celular
}

/** Rotas do portal do cliente: montado em `/portal-cliente/*`, fora do layout interno. */
export default function PortalCliente() {
  return (
    <Routes>
      <Route path="login" element={<LoginPortal portal="cliente" extra={<Link to={`${B}/cadastre-se`}>Ainda não tenho cadastro</Link>} />} />
      <Route path="ativar" element={<LoginPortal portal="cliente" ativar />} />
      <Route path="cadastre-se" element={<Autocadastro />} />
      <Route path="" element={<Protegido><InicioCliente /></Protegido>} />{/* claude-2 — início simplificado (14/12) */}
      <Route path="resumo" element={<Protegido><Area /></Protegido>} />{/* claude-2 — o resumo antigo continua acessível */}
      <Route path="catalogo" element={<Protegido><Catalogo /></Protegido>} />
      <Route path="catalogo/:id" element={<Protegido><Produto /></Protegido>} />
      <Route path="carrinho" element={<Protegido><Carrinho /></Protegido>} />
      <Route path="checkout" element={<Navigate to={`${B}/carrinho`} replace />} />
      <Route path="pedidos" element={<Protegido><Pedidos /></Protegido>} />
      <Route path="pagamentos" element={<Protegido><PagamentosCliente /></Protegido>} />{/* claude-2 — simplificado (14/12) */}
      <Route path="pagamentos/detalhado" element={<Protegido><Pagamentos /></Protegido>} />{/* claude-2 — a tabela completa */}
      <Route path="entregas" element={<Protegido><Entregas /></Protegido>} />
      <Route path="agenda" element={<Protegido><AgendaEntregas /></Protegido>} />{/* claude-2 — V10 pacote A2 */}
      <Route path="devolucoes" element={<Protegido><Devolucoes /></Protegido>} />
      <Route path="chamados" element={<Protegido><AtendimentoCliente /></Protegido>} />{/* claude-2 — simplificado (14/12) */}
      <Route path="chamados/detalhado" element={<Protegido><Chamados /></Protegido>} />{/* claude-2 — a tabela completa */}
      <Route path="avaliacoes" element={<Protegido><Avaliacoes /></Protegido>} />
      <Route path="prazos" element={<Protegido><Prazos /></Protegido>} />{/* claude-2 — V10-COM-06 */}
      <Route path="cadastro" element={<Protegido><Cadastro /></Protegido>} />
      <Route path="meus-projetos" element={<Protegido><MeusProjetos /></Protegido>} />{/* claude-2 — rastreio */}
      <Route path="meus-projetos/:id" element={<Protegido><Projeto /></Protegido>} />{/* claude-2 */}
      <Route path="avisos" element={<Protegido><Avisos /></Protegido>} />{/* claude-2 */}
      <Route path="garantias" element={<Protegido><Garantias /></Protegido>} />{/* claude-2 */}
      <Route path="*" element={<Navigate to={B} replace />} />
    </Routes>
  )
}
