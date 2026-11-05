import { useCallback, useEffect, useState } from 'react'
import { api, brl } from '../api'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}

/** Ficha do produto no catálogo: características, variantes com saldo e imagens (ERP-0027). */
export function DetalheProduto({ id, onFechar, onAdicionar }: { id: number; onFechar: () => void; onAdicionar?: (produtoId: number) => void }) {
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/portal/catalogo/${id}`).then(setD).catch(e => setErro(e.message)) }, [id])
  return (
    <Modal titulo={d ? `${d.codigo} — ${d.descricao}` : 'Produto'} onFechar={onFechar} largo>
      {erro && <div className="erro">{erro}</div>}
      {d && <>
        <p>{brl(d.preco_referencia)} · saldo {Number(d.saldo_disponivel)} {d.unidade}{d.ncm && ` · NCM ${d.ncm}`}</p>
        {d.imagens.length > 0 && <p className="muted">{d.imagens.length} imagem(ns) no cadastro</p>}
        <h3>Ficha técnica</h3>
        {d.ficha.length ? <table><tbody>{d.ficha.map((a: any, i: number) => <tr key={i}><th>{a.grupo ? `${a.grupo} · ` : ''}{a.nome}</th><td>{a.valor}{a.unidade ? ` ${a.unidade}` : ''}</td></tr>)}</tbody></table>
          : <div className="vazio">Sem ficha técnica.</div>}
        {d.variantes.length > 0 && <>
          <h3>Variantes</h3>
          <table><thead><tr>{d.eixos.map((e: string) => <th key={e}>{e}</th>)}<th>Código</th><th className="num">Preço</th><th className="num">Saldo</th><th /></tr></thead>
            <tbody>{d.variantes.map((v: any) => <tr key={v.produto_id}>{d.eixos.map((e: string) => <td key={e}>{v.atributos[e]}</td>)}<td>{v.codigo}</td>
              <td className="num">{brl(v.preco)}</td><td className="num">{Number(v.saldo_disponivel)}</td>
              <td>{onAdicionar && v.ativo && <button className="pequeno" onClick={() => onAdicionar(v.produto_id)}>Adicionar</button>}</td></tr>)}</tbody></table></>}
        {d.variante_de && <p className="muted">Variante ({Object.entries(d.atributos_variante ?? {}).map(([k, v]) => `${k}: ${v}`).join(', ')}) do produto {d.variante_de}.</p>}
        {onAdicionar && !d.variantes.length && <div className="botoes"><button className="primario" onClick={() => onAdicionar(d.produto_id)}>Adicionar ao carrinho</button></div>}
      </>}
    </Modal>
  )
}

export function Carrinho() {
  const [carrinho, setCarrinho] = useState<any | null>(null)
  const [busca, setBusca] = useState('')
  const [catalogo, setCatalogo] = useState<any[]>([])
  const [detalhe, setDetalhe] = useState<number | null>(null)
  const [livre, setLivre] = useState<any | null>(null)
  const [fechar, setFechar] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const carregar = useCallback(() => { api('/portal/carrinho').then(setCarrinho).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const pesquisar = () => tentar(async () => setCatalogo(await api(`/portal/catalogo?limite=50${busca ? `&q=${encodeURIComponent(busca)}` : ''}`)), setErro)
  const adicionar = (produto_id: number, quantidade = 1) => tentar(async () => { setCarrinho(await api('/portal/carrinho/itens', { body: { produto_id, quantidade } })); setMsg('Adicionado ao carrinho') }, setErro)
  return (
    <>
      <div className="topo"><h1>Catálogo e carrinho</h1></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">O carrinho fica guardado até virar solicitação de compra — pode montar aos poucos e voltar depois.</p>
      <div className="filtros"><label>Buscar<input value={busca} onChange={e => setBusca(e.target.value)} onKeyDown={e => e.key === 'Enter' && pesquisar()} placeholder="cimento, tinta…" /></label>
        <button onClick={pesquisar}>Pesquisar</button><button onClick={() => setLivre({ descricao: '', unidade: 'UN', quantidade: 1, valor_estimado: '' })}>Item não cadastrado</button></div>
      {catalogo.length > 0 && <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th className="num">Preço ref.</th><th className="num">Saldo</th><th /></tr></thead>
        <tbody>{catalogo.filter(c => !c.variante_de).map(c => <tr key={c.produto_id}><td>{c.codigo}</td><td>{c.descricao}{c.variantes > 0 && <span className="muted"> · {c.variantes} variante(s)</span>}</td>
          <td className="num">{brl(c.preco_referencia)}</td><td className="num">{Number(c.saldo_disponivel)}</td>
          <td><button className="pequeno" onClick={() => setDetalhe(c.produto_id)}>Ficha</button>{c.variantes === 0 && <button className="pequeno" onClick={() => adicionar(c.produto_id)}>Adicionar</button>}</td></tr>)}</tbody></table></div>}
      <h2>Carrinho {carrinho && `(${carrinho.quantidade_itens})`}</h2>
      {carrinho && <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd.</th><th className="num">Valor est.</th><th className="num">Total</th><th /></tr></thead>
        <tbody>{carrinho.itens.map((i: any) => <tr key={i.id}><td>{i.codigo ? `${i.codigo} ` : ''}{i.descricao}</td>
          <td className="num"><input type="number" min={0.0001} step="any" defaultValue={Number(i.quantidade)} style={{ width: 90 }}
            onBlur={e => Number(e.target.value) !== Number(i.quantidade) && tentar(async () => setCarrinho(await api(`/portal/carrinho/itens/${i.id}`, { method: 'PUT', body: { quantidade: Number(e.target.value) } })), setErro)} /></td>
          <td className="num">{brl(i.valor_estimado)}</td><td className="num">{brl(i.total)}</td>
          <td><button className="pequeno perigo" onClick={() => tentar(async () => setCarrinho(await api(`/portal/carrinho/itens/${i.id}`, { method: 'DELETE' })), setErro)}>Remover</button></td></tr>)}</tbody></table>
        {carrinho.itens.length === 0 ? <div className="vazio">Carrinho vazio.</div> : <>
          <p>Total estimado: <b>{brl(carrinho.total)}</b></p>
          <div className="botoes"><button className="primario" onClick={() => setFechar({ titulo: '', justificativa: '', prioridade: 'NORMAL', data_necessidade: '', enviar: true })}>Gerar solicitação</button>
            <button onClick={async () => (await confirmar('Esvaziar o carrinho?')) && tentar(() => api('/portal/carrinho', { method: 'DELETE' }), setErro, carregar)}>Esvaziar</button></div></>}</div>}
      {detalhe && <DetalheProduto id={detalhe} onFechar={() => setDetalhe(null)} onAdicionar={pid => { adicionar(pid); setDetalhe(null) }} />}
      {livre && <Modal titulo="Item não cadastrado" onFechar={() => setLivre(null)} estreito><div className="form">
        <label className="span4">Descrição<input value={livre.descricao} onChange={e => setLivre({ ...livre, descricao: e.target.value })} /></label>
        <label>Unidade<input value={livre.unidade} onChange={e => setLivre({ ...livre, unidade: e.target.value })} /></label>
        <label>Quantidade<input type="number" value={livre.quantidade} onChange={e => setLivre({ ...livre, quantidade: e.target.value })} /></label>
        <label>Valor estimado<input type="number" value={livre.valor_estimado} onChange={e => setLivre({ ...livre, valor_estimado: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(async () => { setCarrinho(await api('/portal/carrinho/itens', { body: { ...livre, quantidade: Number(livre.quantidade), valor_estimado: Number(livre.valor_estimado) || 0 } })); setLivre(null) }, setErro)}>Adicionar</button></div></div></Modal>}
      {fechar && <Modal titulo="Gerar solicitação de compra" onFechar={() => setFechar(null)}><div className="form">
        <label className="span4">Título<input value={fechar.titulo} onChange={e => setFechar({ ...fechar, titulo: e.target.value })} /></label>
        <label className="span4">Justificativa<textarea rows={3} value={fechar.justificativa} onChange={e => setFechar({ ...fechar, justificativa: e.target.value })} /></label>
        <label>Prioridade<select value={fechar.prioridade} onChange={e => setFechar({ ...fechar, prioridade: e.target.value })}><option>NORMAL</option><option>URGENTE</option><option>EMERGENCIA</option></select></label>
        <label>Necessário em<input type="date" value={fechar.data_necessidade} onChange={e => setFechar({ ...fechar, data_necessidade: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={fechar.enviar} onChange={e => setFechar({ ...fechar, enviar: e.target.checked })} /> Já enviar para aprovação</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(async () => {
          const s: any = await api('/portal/carrinho/finalizar', { body: { ...fechar, data_necessidade: fechar.data_necessidade || null } })
          setMsg(`Solicitação ${s.numero ?? s.id} criada (${s.estado})`); setFechar(null)
        }, setErro, carregar)}>Gerar</button></div></div></Modal>}
    </>
  )
}
