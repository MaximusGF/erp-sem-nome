import { useCallback, useEffect, useState } from 'react'
import { api, brl } from '../api'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'

type Item = { produto_id: string; preco: string }

export default function TabelasPreco() {
  const [tabelas, setTabelas] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [editando, setEditando] = useState<any | null>(null)
  const [itens, setItens] = useState<Item[]>([])
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => { api('/movimentos/tabelas-preco').then(setTabelas).catch(e => setErro(e.message)) }, [])
  useEffect(() => {
    carregar()
    api('/cadastros/produtos?ativo=true').then(setProdutos)
  }, [carregar])

  const abrir = (t: any) => {
    setErro('')
    setEditando(t)
    setItens((t.itens ?? []).map((i: any) => ({ produto_id: String(i.produto_id), preco: String(i.preco) })))
  }

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    const corpo = {
      codigo: editando.codigo, descricao: editando.descricao, ativa: !!editando.ativa,
      itens: itens.filter(i => i.produto_id).map(i => ({ produto_id: Number(i.produto_id), preco: Number(i.preco || 0) })),
    }
    try {
      if (editando.id) await api(`/movimentos/tabelas-preco/${editando.id}`, { method: 'PUT', body: corpo })
      else await api('/movimentos/tabelas-preco', { body: corpo })
      setEditando(null)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const excluir = async () => {
    if (!(await confirmar('Excluir esta tabela de preço?'))) return
    try {
      await api(`/movimentos/tabelas-preco/${editando.id}`, { method: 'DELETE' })
      setEditando(null)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const setItem = (n: number, k: keyof Item, v: string) => setItens(its => its.map((it, i) => (i === n ? { ...it, [k]: v } : it)))

  return (
    <>
      <div className="topo">
        <h1>Tabelas de preço</h1>
        <button className="primario" onClick={() => abrir({ codigo: '', descricao: '', ativa: true, itens: [] })}>Nova tabela</button>
      </div>
      {erro && !editando && <div className="erro">{erro}</div>}
      <div className="tabela">
        <table>
          <thead><tr><th>Código</th><th>Descrição</th><th className="num">Produtos</th><th>Ativa</th></tr></thead>
          <tbody>
            {tabelas.map(t => (
              <tr key={t.id} className="clicavel" onClick={() => abrir(t)}>
                <td>{t.codigo}</td><td>{t.descricao}</td><td className="num">{t.itens.length}</td><td>{t.ativa ? 'Sim' : 'Não'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {tabelas.length === 0 && <div className="vazio">Nenhuma tabela cadastrada.</div>}
      </div>

      {editando && (
        <Modal titulo={editando.id ? 'Editar tabela de preço' : 'Nova tabela de preço'} onFechar={() => setEditando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <div className="form">
              <label className="span1">Código *<input required value={editando.codigo} onChange={e => setEditando({ ...editando, codigo: e.target.value })} /></label>
              <label className="span2">Descrição *<input required value={editando.descricao} onChange={e => setEditando({ ...editando, descricao: e.target.value })} /></label>
              <label className="span1 check"><input type="checkbox" checked={editando.ativa} onChange={e => setEditando({ ...editando, ativa: e.target.checked })} />Ativa</label>
            </div>
            <div className="tabela" style={{ marginTop: 12 }}>
              <table>
                <thead><tr><th>Produto</th><th className="num">Preço padrão</th><th className="num">Preço na tabela</th><th /></tr></thead>
                <tbody>
                  {itens.map((it, n) => (
                    <tr key={n}>
                      <td>
                        <select value={it.produto_id} onChange={e => setItem(n, 'produto_id', e.target.value)}>
                          <option value="" />
                          {produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} - {p.descricao}</option>)}
                        </select>
                      </td>
                      <td className="num">{brl(produtos.find(p => String(p.id) === it.produto_id)?.preco_venda)}</td>
                      <td className="num"><input type="number" step="0.01" min="0" style={{ width: 120 }} value={it.preco} onChange={e => setItem(n, 'preco', e.target.value)} /></td>
                      <td className="acoes"><button type="button" className="pequeno perigo" onClick={() => setItens(its => its.filter((_, i) => i !== n))}>Remover</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <button type="button" style={{ marginTop: 8 }} onClick={() => setItens(its => [...its, { produto_id: '', preco: '' }])}>+ Adicionar produto</button>
            <div className="botoes">
              {editando.id && <button type="button" className="perigo" onClick={excluir}>Excluir</button>}
              <button type="button" onClick={() => setEditando(null)}>Cancelar</button>
              <button type="submit" className="primario">Salvar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
