import { useCallback, useEffect, useState } from 'react'
import { api, baixar, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'

const SISTEMAS = ['GLOBAIS', 'CADASTROS', 'COMERCIAL', 'COMPRAS', 'ESTOQUE', 'FISCAL', 'FINANCEIRO', 'CONTABIL',
                  'PATRIMONIO', 'RH']

export default function ConsultasSQL() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [params, setParams] = useState<Record<string, string>>({})
  const [res, setRes] = useState<any | null>(null)
  const [editando, setEditando] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => { api('/consultas-sql').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar() }, [carregar])

  const abrir = (c: any) => {
    setSel(c); setRes(null); setErro('')
    setParams(Object.fromEntries((c.parametros ?? []).map((p: string) => [p, ''])))
  }

  const executar = async () => {
    setErro(''); setRes(null)
    try { setRes(await api(`/consultas-sql/${sel.id}/executar`, { body: { parametros: params, max_linhas: 5000 } })) }
    catch (e: any) { setErro(e.message) }
  }

  const exportar = async (formato: string) => {
    if (!res) return
    await baixar('/relatorios/exportar', { method: 'POST', body: {
      titulo: sel.titulo, formato, colunas: res.colunas.map((c: string) => ({ chave: c, rotulo: c, tipo: 'texto' })),
      linhas: res.linhas.map((l: any[]) => Object.fromEntries(res.colunas.map((c: string, i: number) => [c, l[i]]))) } })
  }

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    setErro('')
    const corpo = { ...editando, perfis: [] }
    try {
      if (editando.id) await api(`/consultas-sql/${editando.id}`, { method: 'PUT', body: corpo })
      else await api('/consultas-sql', { body: corpo })
      setEditando(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo"><h1>Consultas SQL</h1>
        {pode('CONSULTAS_SQL', 'incluir') && <button className="primario" onClick={() =>
          setEditando({ codigo: '', titulo: '', sistema: 'GLOBAIS', sentenca: 'SELECT ', somente_coligada_atual: false })}>Nova consulta</button>}
      </div>
      <p className="muted">Somente leitura: a consulta aceita apenas SELECT. Qualquer tentativa de alterar o banco é recusada.</p>
      {erro && !editando && <div className="erro">{erro}</div>}
      <div className="duas-colunas">
        <div className="tabela"><table>
          <thead><tr><th>Código</th><th>Título</th><th>Sistema</th></tr></thead>
          <tbody>{lista.map(c => (
            <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => abrir(c)}>
              <td>{c.codigo}</td><td>{c.titulo}</td><td>{c.sistema}</td></tr>
          ))}</tbody>
        </table>{lista.length === 0 && <div className="vazio">Nenhuma consulta salva.</div>}</div>
        <div>
          {sel && (
            <div className="card">
              <div className="topo" style={{ marginBottom: 8 }}><strong>{sel.titulo}</strong>
                {pode('CONSULTAS_SQL', 'alterar') && <button className="pequeno" onClick={() => setEditando({ ...sel,
                  somente_coligada_atual: sel.coligada_id != null })}>Editar</button>}</div>
              <pre className="sql">{sel.sentenca}</pre>
              {(sel.parametros ?? []).length > 0 && (
                <div className="form">{sel.parametros.map((p: string) => (
                  <label key={p} className="span2">{p}<input value={params[p] ?? ''} onChange={e => setParams({ ...params, [p]: e.target.value })} /></label>
                ))}</div>
              )}
              <div className="botoes" style={{ justifyContent: 'flex-start' }}>
                <button className="primario" onClick={executar}>Executar</button>
                {res && <><button onClick={() => exportar('xlsx')}>Excel</button><button onClick={() => exportar('pdf')}>PDF</button>
                  <button onClick={() => exportar('csv')}>CSV</button></>}
              </div>
            </div>
          )}
        </div>
      </div>
      {erro && sel && <div className="erro" style={{ marginTop: 12 }}>{erro}</div>}
      {res && (
        <div className="tabela" style={{ marginTop: 12 }}>
          <div className="muted" style={{ padding: '6px 10px' }}>{res.linhas.length} linha(s) · {res.tempo_ms} ms{res.truncado ? ' · truncado' : ''}</div>
          <table>
            <thead><tr>{res.colunas.map((c: string) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{res.linhas.map((l: any[], i: number) => (
              <tr key={i}>{l.map((v, j) => <td key={j} className={typeof v === 'number' ? 'num' : ''}>{typeof v === 'number' ? num(v, 2) : String(v ?? '')}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {editando && (
        <Modal titulo={editando.id ? 'Editar consulta' : 'Nova consulta'} onFechar={() => setEditando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <div className="form">
              <label className="span1">Código<input required value={editando.codigo} onChange={e => setEditando({ ...editando, codigo: e.target.value })} /></label>
              <label className="span2">Título<input required value={editando.titulo} onChange={e => setEditando({ ...editando, titulo: e.target.value })} /></label>
              <label className="span1">Sistema<select value={editando.sistema} onChange={e => setEditando({ ...editando, sistema: e.target.value })}>
                {SISTEMAS.map(s => <option key={s}>{s}</option>)}</select></label>
              <label className="span4">Sentença SQL (somente SELECT; use :param e :$CODCOLIGADA)
                <textarea rows={8} className="sql" required value={editando.sentenca} onChange={e => setEditando({ ...editando, sentenca: e.target.value })} /></label>
              <label className="span4 check"><input type="checkbox" checked={editando.somente_coligada_atual}
                onChange={e => setEditando({ ...editando, somente_coligada_atual: e.target.checked })} />Exclusiva da coligada atual</label>
            </div>
            <div className="botoes">
              <button type="button" onClick={async () => {
                setErro('')
                try { setRes(await api('/consultas-sql/testar', { body: { sentenca: editando.sentenca, parametros: {}, max_linhas: 50 } })); setEditando(null) }
                catch (e: any) { setErro(e.message) }
              }}>Testar</button>
              <button type="button" onClick={() => setEditando(null)}>Cancelar</button>
              <button type="submit" className="primario">Salvar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
