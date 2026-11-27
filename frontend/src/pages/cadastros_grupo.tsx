// claude-2 — Cadastros do grupo (decisão de 27/11/2026): cada empresa vê e mexe só nos próprios cadastros. O que já
// existia ficou "do grupo" — todas as empresas veem e usam, só o administrador altera. Aqui o administrador geral decide,
// cadastro a cadastro ou em lote, se continua do grupo ou passa a ser de uma empresa (e pode devolver ao grupo).
import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'

const D = '/grupo/distribuicao'
type Resumo = { entidade: string; nome: string; do_grupo: number; por_empresa: { coligada_id: number; quantidade: number }[] }
type Linha = { id: number; descricao: string; coligada_id: number | null }
type Empresa = { id: number; codigo: number; razao_social: string; nome_fantasia?: string | null }

export default function CadastrosGrupo() {
  const [resumo, setResumo] = useState<Resumo[]>([])
  const [empresas, setEmpresas] = useState<Empresa[]>([])
  const [entidade, setEntidade] = useState('')
  const [situacao, setSituacao] = useState('GRUPO')
  const [filtroEmpresa, setFiltroEmpresa] = useState('')
  const [busca, setBusca] = useState('')
  const [linhas, setLinhas] = useState<Linha[]>([])
  const [marcados, setMarcados] = useState<Set<number>>(new Set())
  const [destino, setDestino] = useState('')
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')
  const [ocupado, setOcupado] = useState(false)

  const nomeEmpresa = (id: number | null) => {
    if (id == null) return 'Grupo'
    const e = empresas.find(x => x.id === id)
    return e ? `${e.codigo} — ${e.nome_fantasia || e.razao_social}` : `Empresa ${id}`
  }
  const carregarResumo = useCallback(() => {
    api<Resumo[]>(D).then(r => { setResumo(r); setEntidade(e => e || r[0]?.entidade || '') }).catch(e => setErro(e.message))
  }, [])
  const carregarLinhas = useCallback(() => {
    if (!entidade) return
    const p = new URLSearchParams({ situacao })
    if (situacao === 'EMPRESA' && filtroEmpresa) p.set('coligada_id', filtroEmpresa)
    if (busca.trim()) p.set('q', busca.trim())
    api<Linha[]>(`${D}/${entidade}?${p}`).then(l => { setLinhas(l); setMarcados(new Set()) }).catch(e => setErro(e.message))
  }, [entidade, situacao, filtroEmpresa, busca])

  useEffect(() => { carregarResumo(); api<Empresa[]>('/coligadas').then(setEmpresas).catch(() => setEmpresas([])) }, [carregarResumo])
  useEffect(() => { carregarLinhas() }, [carregarLinhas])

  const alternar = (id: number) => setMarcados(m => { const n = new Set(m); n.has(id) ? n.delete(id) : n.add(id); return n })
  const todos = linhas.length > 0 && marcados.size === linhas.length
  const mover = async () => {
    setOcupado(true); setErro(''); setAviso('')
    try {
      const r = await api<{ alterados: number }>(`${D}/${entidade}`, {
        method: 'PUT', body: { ids: [...marcados], coligada_id: destino === 'GRUPO' ? null : Number(destino) } })
      setAviso(`${r.alterados} cadastro(s) agora ${destino === 'GRUPO' ? 'do grupo' : `da empresa ${nomeEmpresa(Number(destino))}`}.`)
      carregarResumo(); carregarLinhas()
    } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }

  const atual = resumo.find(r => r.entidade === entidade)
  return <>
    <div className="topo"><h1>Cadastros do grupo</h1></div>
    <p className="muted">Cada empresa vê e altera só os próprios cadastros. Os que já existiam ficaram <b>do grupo</b>: todas as empresas
      continuam vendo e usando, mas só o administrador altera ou exclui. Aqui você decide se cada um continua do grupo ou passa a
      ser de uma empresa, e pode devolvê-lo ao grupo quando quiser. O que um usuário cria daqui para frente já nasce na empresa dele.</p>
    {erro && <div className="erro">{erro}</div>}
    {aviso && <div className="ok">{aviso}</div>}

    <div className="tabela"><table><thead><tr><th>Cadastro</th><th>Do grupo</th><th>Por empresa</th><th /></tr></thead><tbody>
      {resumo.map(r => <tr key={r.entidade} className={r.entidade === entidade ? 'selecionada' : ''}>
        <td><b>{r.nome}</b></td><td>{r.do_grupo}</td>
        <td>{r.por_empresa.length ? r.por_empresa.map(p => `${nomeEmpresa(p.coligada_id)}: ${p.quantidade}`).join(' · ') : <span className="muted">nenhum</span>}</td>
        <td><button className="pequeno" onClick={() => { setEntidade(r.entidade); setAviso('') }}>Ver</button></td>
      </tr>)}
    </tbody></table></div>

    {atual && <>
      <h2>{atual.nome}</h2>
      <div className="form">
        <label>Mostrar<select value={situacao} onChange={e => setSituacao(e.target.value)}>
          <option value="GRUPO">Do grupo</option><option value="EMPRESA">De uma empresa</option><option value="TODOS">Todos</option></select></label>
        {situacao === 'EMPRESA' && <label>Empresa<select value={filtroEmpresa} onChange={e => setFiltroEmpresa(e.target.value)}>
          <option value="">Todas</option>{empresas.map(e => <option key={e.id} value={e.id}>{nomeEmpresa(e.id)}</option>)}</select></label>}
        <label className="span2">Buscar<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Nome, descrição ou código" /></label>
      </div>
      <div className="tabela"><table><thead><tr>
        <th><input type="checkbox" aria-label="Marcar todos" checked={todos} onChange={() => setMarcados(todos ? new Set() : new Set(linhas.map(l => l.id)))} /></th>
        <th>Cadastro</th><th>Hoje é de</th></tr></thead><tbody>
        {linhas.map(l => <tr key={l.id}>
          <td><input type="checkbox" aria-label={`Marcar ${l.descricao}`} checked={marcados.has(l.id)} onChange={() => alternar(l.id)} /></td>
          <td>{l.descricao}</td><td>{nomeEmpresa(l.coligada_id)}</td></tr>)}
      </tbody></table>{!linhas.length && <div className="vazio">Nada para mostrar com esse filtro.</div>}</div>
      <div className="form">
        <label className="span2">Mover os marcados para<select value={destino} onChange={e => setDestino(e.target.value)}>
          <option value="">Escolha…</option><option value="GRUPO">Grupo (todas as empresas veem)</option>
          {empresas.map(e => <option key={e.id} value={e.id}>{nomeEmpresa(e.id)}</option>)}</select></label>
      </div>
      <div className="botoes"><button className="primario" disabled={ocupado || !marcados.size || !destino} onClick={mover}>
        Mover {marcados.size || ''} cadastro(s)</button></div>
    </>}
  </>
}
