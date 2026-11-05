import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useDado<T = any>(caminho: string | null) {
  const [dado, setDado] = useState<T | null>(null)
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => { if (caminho) api<T>(caminho).then(d => { setErro(''); setDado(d) }).catch(e => setErro(e.message)) }, [caminho])
  useEffect(recarregar, [recarregar])
  return { dado, recarregar, erro }
}
const quando = (v?: string | null) => v ? new Date(v).toLocaleString('pt-BR') : '—'
const ROTA_CADASTRO: Record<string, [string, string]> = { PARCEIRO: ['/cadastros/parceiros', 'nome'], NATUREZA: ['/cadastros/naturezas', 'descricao'],
  CENTRO_CUSTO: ['/contabil/centros-custo', 'descricao'], FILIAL: ['/filiais', 'razao_social'] }

// ---- fila de resolução cadastral ------------------------------------------------------------------

export function ResolucaoCadastral() {
  const [estado, setEstado] = useState('ABERTA')
  const fila = useDado<any[]>(`/integracoes/pendencias-cadastrais?estado=${estado}`)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const [aberta, setAberta] = useState<any | null>(null)
  const [opcoes, setOpcoes] = useState<any[]>([])
  const [escolha, setEscolha] = useState('')
  const [cadastro, setCadastro] = useState({ nome: '', uf: '', cidade: '' })
  const abrir = (p: any) => {
    setAberta(p); setEscolha(''); setCadastro({ nome: '', uf: '', cidade: '' })
    const [rota] = ROTA_CADASTRO[p.entidade] ?? []
    if (rota) api<any[]>(rota).then(setOpcoes).catch(() => setOpcoes([]))
  }
  const resultado = (r: any) => setMsg(`Resolvido${r.mapeado_para ? ` → ${r.mapeado_para}` : ''}: ${r.reprocessadas.map((x: any) => `operação ${x.operacao_id} ${x.estado}${x.erro ? ` (${x.erro})` : ''}`).join('; ') || 'nenhuma operação esperando'}`)
  return (
    <>
      <div className="topo"><h1>Resolução cadastral das integrações</h1>
        <select value={estado} onChange={e => setEstado(e.target.value)}><option value="ABERTA">Abertas</option><option value="RESOLVIDA">Resolvidas</option><option value="DESCARTADA">Descartadas</option></select></div>
      {(erro || fila.erro) && <div className="erro">{erro || fila.erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">Códigos que os sistemas de origem mandaram e o ERP não reconhece. A operação fica pendente, não é perdida. Resolver é dizer a qual
        cadastro do ERP o código corresponde (ou cadastrar o parceiro): o mapeamento vale daí em diante e as operações que esperavam são reprocessadas.</p>
      <div className="tabela"><table><thead><tr><th>Sistema</th><th>Tipo</th><th>Código na origem</th><th>Mensagem</th><th className="num">Esperando</th><th>Atualizada</th><th /></tr></thead>
        <tbody>{(fila.dado ?? []).map(p => <tr key={p.id}><td>{p.sistema}</td><td>{p.entidade}</td><td><b>{p.id_externo}</b></td><td>{p.mensagem}</td>
          <td className="num">{p.aguardando}</td><td>{quando(p.atualizado_em)}</td>
          <td>{p.estado === 'ABERTA' && <button className="pequeno" onClick={() => abrir(p)}>Resolver</button>}</td></tr>)}</tbody></table>
        {fila.dado?.length === 0 && <div className="vazio">Nada nesta situação.</div>}</div>
      {aberta && <Modal titulo={`${aberta.entidade} '${aberta.id_externo}' de ${aberta.sistema}`} onFechar={() => setAberta(null)}>
        <p className="muted">Operações esperando: {aberta.operacoes.filter((o: any) => o.estado === 'PENDENTE').map((o: any) => `${o.tipo} ${o.external_id}`).join(', ') || 'nenhuma'}</p>
        <div className="form"><label className="span3">Corresponde a<select value={escolha} onChange={e => setEscolha(e.target.value)}><option value="">—</option>
          {opcoes.map(o => <option key={o.id} value={o.id}>{o.codigo ? `${o.codigo} ` : o.cpf_cnpj ? `${o.cpf_cnpj} ` : ''}{o[(ROTA_CADASTRO[aberta.entidade] ?? [])[1]] ?? o.nome}</option>)}</select></label>
          <div className="botoes"><button className="primario" disabled={!escolha} onClick={() => tentar(async () => { resultado(await api(`/integracoes/pendencias-cadastrais/${aberta.id}/mapear`, { body: { registro_id: Number(escolha) } })); setAberta(null) }, setErro, fila.recarregar)}>Mapear e reprocessar</button></div></div>
        {aberta.entidade === 'PARCEIRO' && aberta.sugestao?.documento?.length >= 11 && <>
          <h3>Ou cadastrar {aberta.sugestao.papel === 'FORNECEDOR' ? 'o fornecedor' : 'o cliente'} {aberta.sugestao.documento}</h3>
          <div className="form"><label className="span2">Nome<input value={cadastro.nome} onChange={e => setCadastro({ ...cadastro, nome: e.target.value })} /></label>
            <label>UF<input value={cadastro.uf} maxLength={2} onChange={e => setCadastro({ ...cadastro, uf: e.target.value.toUpperCase() })} /></label>
            <label>Cidade<input value={cadastro.cidade} onChange={e => setCadastro({ ...cadastro, cidade: e.target.value })} /></label>
            <div className="botoes span4"><button onClick={() => tentar(async () => { resultado(await api(`/integracoes/pendencias-cadastrais/${aberta.id}/cadastrar`, { body: { ...cadastro, cidade: cadastro.cidade || null } })); setAberta(null) }, setErro, fila.recarregar)}>Cadastrar e reprocessar</button></div></div></>}
        <div className="botoes"><button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do descarte (as operações serão rejeitadas):'); if (m) tentar(async () => { const r: any = await api(`/integracoes/pendencias-cadastrais/${aberta.id}/descartar`, { body: { motivo: m } }); setMsg(`${r.operacoes_rejeitadas} operação(ões) rejeitada(s)`); setAberta(null) }, setErro, fila.recarregar) }}>Descartar</button></div>
      </Modal>}
    </>
  )
}

// ---- trace distribuído ----------------------------------------------------------------------------

function Span({ s, inicio, total, nivel }: { s: any; inicio: number; total: number; nivel: number }) {
  const ini = new Date(s.inicio).getTime()
  const esq = total ? ((ini - inicio) / total) * 100 : 0
  const larg = total ? Math.max(1, ((s.duracao_ms ?? 0) / total) * 100) : 100
  return <>
    <tr><td style={{ paddingLeft: 8 + nivel * 16 }}>{s.nome}<div className="muted">{s.tipo}{s.referencia ? ` · ${s.referencia}` : ''}</div></td>
      <td style={{ width: '40%' }}><div style={{ position: 'relative', height: 10, background: 'var(--border)' }}>
        <div style={{ position: 'absolute', left: `${esq}%`, width: `${Math.min(larg, 100 - esq)}%`, height: 10, background: s.status === 'ERRO' ? 'var(--danger)' : 'var(--info)' }} /></div></td>
      <td className="num">{s.duracao_ms ?? 0} ms</td><td><span className={`status ${s.status === 'ERRO' ? 'CANCELADO' : 'FATURADO'}`}>{rotuloCodigo(s.status)}</span></td></tr>
    {s.filhos.map((f: any) => <Span key={f.span_id} s={f} inicio={inicio} total={total} nivel={nivel + 1} />)}
  </>
}

export function Traces() {
  const [erros, setErros] = useState(false)
  const lista = useDado<any[]>(`/integracoes/traces?somente_erros=${erros}`)
  const [busca, setBusca] = useState('')
  const [trace, setTrace] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const abrir = (id: string) => tentar(async () => setTrace(await api(`/integracoes/traces/${id.trim()}`)), setErro)
  return (
    <>
      <div className="topo"><h1>Trace das integrações</h1>
        <div className="botoes" style={{ marginTop: 0 }}><input placeholder="trace id" value={busca} onChange={e => setBusca(e.target.value)} /><button onClick={() => abrir(busca)}>Abrir</button></div></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
      <p className="muted">Cada chamada à API pública abre (ou continua, pelo cabeçalho <code>traceparent</code> W3C) um trace: requisição, operação, eventos publicados e
        webhooks entregues, com duração e erro de cada trecho. O ERP devolve o <code>traceparent</code> e manda adiante aos assinantes.</p>
      <label className="check"><input type="checkbox" checked={erros} onChange={e => setErros(e.target.checked)} /> Só com erro</label>
      <div className="tabela"><table><thead><tr><th>Quando</th><th>Requisição</th><th className="num">Duração</th><th>HTTP</th><th>Trace</th></tr></thead>
        <tbody>{(lista.dado ?? []).map(t => <tr key={t.trace_id + t.inicio} className="clicavel" onClick={() => abrir(t.trace_id)}><td>{quando(t.inicio)}</td><td>{t.nome}</td>
          <td className="num">{t.duracao_ms} ms</td><td><span className={`status ${t.status === 'ERRO' ? 'CANCELADO' : 'FATURADO'}`}>{rotuloCodigo(t.atributos.http_status)}</span></td>
          <td className="muted">{t.trace_id}</td></tr>)}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nenhuma chamada registrada.</div>}</div>
      {trace && <Modal titulo={`Trace ${trace.trace_id}`} onFechar={() => setTrace(null)} largo>
        <p>{trace.spans} trecho(s) · {trace.duracao_ms} ms · {trace.erros} com erro</p>
        <table><tbody>{trace.raiz.map((s: any) => <Span key={s.span_id} s={s} inicio={new Date(trace.inicio).getTime()} total={trace.duracao_ms || 1} nivel={0} />)}</tbody></table>
        {trace.raiz.length === 0 && <div className="vazio">Trace não encontrado.</div>}
      </Modal>}
    </>
  )
}
