import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, baixar, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'

const SISTEMAS = ['GLOBAIS', 'CADASTROS', 'COMERCIAL', 'COMPRAS', 'ESTOQUE', 'FISCAL', 'FINANCEIRO', 'CONTABIL',
                  'PATRIMONIO', 'RH']

type Rascunho = { id?: number; codigo: string; titulo: string; sistema: string; sentenca: string;
                  somente_coligada_atual: boolean; perfis: number[] }
type Coluna = { nome: string; tipo: string; nulo: boolean; descricao: string }
type Tabela = { nome: string; descricao: string; visao: boolean; colunas: Coluna[];
                relacoes: { coluna: string; tabela: string; coluna_destino: string }[] }
type Dicionario = { visoes_seguras: boolean; total_tabelas: number;
                    modulos: { chave: string; nome: string; tabelas: Tabela[] }[] }

const VAZIO: Rascunho = { codigo: '', titulo: '', sistema: 'GLOBAIS', sentenca: 'SELECT ', somente_coligada_atual: false,
                          perfis: [] }

const EXEMPLOS: { titulo: string; exige: string[]; seguranca?: boolean; sql: string }[] = [
  { titulo: 'Títulos × empresa × parceiro', exige: ['titulos', 'filiais', 'coligadas', 'parceiros'], sql:
`SELECT c.razao_social AS empresa, f.codigo AS filial, p.nome AS parceiro,
       t.tipo, t.numero, t.parcela, t.vencimento, t.valor, t.saldo, t.status
FROM titulos t
JOIN filiais f ON f.id = t.filial_id
JOIN coligadas c ON c.id = f.coligada_id
JOIN parceiros p ON p.id = t.parceiro_id
WHERE f.coligada_id = :$CODCOLIGADA
ORDER BY t.vencimento` },
  { titulo: 'Usuários × empresas', exige: ['vw_usuario_acessos'], seguranca: true, sql:
`SELECT a.usuario, a.email, a.empresa, a.sistema, a.perfil, a.supervisor
FROM vw_usuario_acessos a
JOIN vw_usuarios u ON u.id = a.usuario_id
WHERE u.ativo = TRUE
ORDER BY a.usuario, a.empresa, a.sistema` },
  { titulo: 'Saldo em aberto por empresa', exige: ['titulos', 'filiais', 'coligadas'], sql:
`SELECT c.razao_social AS empresa, t.tipo, COUNT(*) AS titulos, SUM(t.saldo) AS saldo_aberto
FROM titulos t
JOIN filiais f ON f.id = t.filial_id
JOIN coligadas c ON c.id = f.coligada_id
WHERE t.status IN ('ABERTO', 'PARCIAL')
GROUP BY c.razao_social, t.tipo
ORDER BY c.razao_social, t.tipo` },
  { titulo: 'Tabelas de um módulo', exige: ['vw_dicionario_tabelas'], sql:
`SELECT modulo, tabela, descricao, colunas, registros_aprox
FROM vw_dicionario_tabelas
WHERE modulo = 'FINANCEIRO'
ORDER BY tabela` },
]

/** Mesma regra do backend (executor.parametros): `:nome`, fora de comentários e textos, sem `::` e sem `:$`. */
function parametrosDe(sql: string): string[] {
  const limpo = sql.replace(/\/\*[\s\S]*?\*\//g, ' ').replace(/--[^\n]*/g, ' ').replace(/'(?:[^']|'')*'/g, "''")
  const achados = new Set<string>()
  for (const m of limpo.matchAll(/(?<![:\w]):(?!\$)([A-Za-z_][A-Za-z0-9_]*)/g)) achados.add(m[1])
  return [...achados].sort()
}

const daConsulta = (c: any): Rascunho => ({ id: c.id, codigo: c.codigo, titulo: c.titulo, sistema: c.sistema,
  sentenca: c.sentenca, somente_coligada_atual: c.coligada_id != null, perfis: c.perfis ?? [] })

export default function ConsultasSQL() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)          // versão salva (sempre a do servidor)
  const [rascunho, setRascunho] = useState<Rascunho | null>(null)  // o que está no editor
  const [params, setParams] = useState<Record<string, string>>({})
  const [res, setRes] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [info, setInfo] = useState('')
  const [comoNova, setComoNova] = useState<{ codigo: string; titulo: string } | null>(null)
  const [dic, setDic] = useState<Dicionario | null>(null)
  const editor = useRef<HTMLTextAreaElement>(null)

  const limparResultado = () => { setRes(null); setErro(''); setInfo('') }

  /** Recarrega a lista e, se pedido, a consulta do servidor: o editor nunca fica com o SQL antigo. */
  const carregar = useCallback(async (selecionar?: number) => {
    try {
      setLista(await api('/consultas-sql'))
      if (selecionar) {
        const c = await api(`/consultas-sql/${selecionar}`)
        setSel(c); setRascunho(daConsulta(c))
      }
    } catch (e: any) { setErro(e.message) }
  }, [])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { api<Dicionario>('/consultas/dicionario').then(setDic).catch(() => setDic(null)) }, [])

  const abrir = async (c: any) => {
    limparResultado(); setParams({})
    await carregar(c.id)
  }
  const nova = () => { limparResultado(); setParams({}); setSel(null); setRascunho({ ...VAZIO }) }

  const alterado = useMemo(() => {
    if (!rascunho) return false
    if (!sel) return true
    const salvo = daConsulta(sel)
    return (['codigo', 'titulo', 'sistema', 'sentenca', 'somente_coligada_atual'] as const)
      .some(k => salvo[k] !== rascunho[k])
  }, [sel, rascunho])
  const parametros = useMemo(() => rascunho ? parametrosDe(rascunho.sentenca) : [], [rascunho])
  const podeSalvar = rascunho ? pode('CONSULTAS_SQL', rascunho.id ? 'alterar' : 'incluir') : false
  const podeEditar = podeSalvar || pode('CONSULTAS_SQL', 'executar')

  const editar = (campos: Partial<Rascunho>) => {
    if (!rascunho) return
    setRascunho({ ...rascunho, ...campos }); limparResultado()
  }

  const executar = async () => {
    if (!rascunho) return
    limparResultado()
    const valores = Object.fromEntries(parametros.map(p => [p, params[p] ?? '']))
    try {
      if (sel && !alterado) setRes(await api(`/consultas-sql/${sel.id}/executar`, { body: { parametros: valores, max_linhas: 5000 } }))
      else setRes(await api('/consultas-sql/previa', { body: { sentenca: rascunho.sentenca, parametros: valores,
        max_linhas: 5000, consulta_id: sel?.id ?? null } }))
    } catch (e: any) { setErro(e.message) }
  }

  const salvar = async () => {
    if (!rascunho) return
    limparResultado()
    const corpo = { codigo: rascunho.codigo, titulo: rascunho.titulo, sistema: rascunho.sistema,
                    sentenca: rascunho.sentenca, somente_coligada_atual: rascunho.somente_coligada_atual,
                    perfis: rascunho.perfis }
    try {
      const salvo = rascunho.id ? await api(`/consultas-sql/${rascunho.id}`, { method: 'PUT', body: corpo })
                                : await api('/consultas-sql', { body: corpo })
      await carregar(salvo.id)
      setInfo(rascunho.id ? 'Consulta atualizada.' : 'Consulta incluída.')
    } catch (e: any) { setErro(e.message) }
  }

  const salvarComoNova = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!rascunho || !comoNova) return
    limparResultado()
    try {
      const salvo = await api('/consultas-sql', { body: { codigo: comoNova.codigo, titulo: comoNova.titulo,
        sistema: rascunho.sistema, sentenca: rascunho.sentenca, somente_coligada_atual: rascunho.somente_coligada_atual,
        perfis: rascunho.perfis } })
      setComoNova(null)
      await carregar(salvo.id)
      setInfo('Consulta incluída como nova.')
    } catch (e: any) { setErro(e.message) }
  }

  /** Insere o texto na posição do cursor do editor (ou substitui a seleção). */
  const inserir = (texto: string) => {
    if (!rascunho || !podeEditar) return
    const el = editor.current
    const atual = rascunho.sentenca
    const ini = el ? el.selectionStart : atual.length
    const fim = el ? el.selectionEnd : atual.length
    const novo = atual.slice(0, ini) + texto + atual.slice(fim)
    editar({ sentenca: novo })
    requestAnimationFrame(() => {
      if (!editor.current) return
      editor.current.focus()
      editor.current.setSelectionRange(ini + texto.length, ini + texto.length)
    })
  }
  const usarExemplo = (sql: string) => {
    if (!rascunho) return
    const vazio = ['', 'SELECT'].includes(rascunho.sentenca.trim().toUpperCase())
    if (vazio) editar({ sentenca: sql })
    else inserir(`\n${sql}\n`)
  }

  const exportar = async (formato: string) => {
    if (!res) return
    await baixar('/relatorios/exportar', { method: 'POST', body: {
      titulo: rascunho?.titulo || 'Consulta SQL', formato,
      colunas: res.colunas.map((c: string) => ({ chave: c, rotulo: c, tipo: 'texto' })),
      linhas: res.linhas.map((l: any[]) => Object.fromEntries(res.colunas.map((c: string, i: number) => [c, l[i]]))) } })
  }

  return (
    <>
      <div className="topo"><h1>Consultas SQL</h1>
        {pode('CONSULTAS_SQL', 'incluir') && <button className="primario" onClick={nova}>Nova consulta</button>}
      </div>
      <p className="muted">Somente leitura: a consulta aceita apenas SELECT. Qualquer tentativa de alterar o banco é recusada.
        Use o dicionário ao lado para achar tabelas, colunas e o JOIN entre elas.</p>
      {erro && !rascunho && <div className="erro">{erro}</div>}
      <div className="consultas-grade">
        <div className="tabela"><table>
          <thead><tr><th>Código</th><th>Título</th></tr></thead>
          <tbody>{lista.map(c => (
            <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => abrir(c)}
                title={c.sistema}><td>{c.codigo}</td><td>{c.titulo}</td></tr>
          ))}</tbody>
        </table>{lista.length === 0 && <div className="vazio">Nenhuma consulta salva.</div>}</div>

        <div className="consultas-editor">
          {!rascunho && <div className="card vazio">Escolha uma consulta na lista ou crie uma nova.</div>}
          {rascunho && (
            <div className="card">
              <div className="form">
                <label className="span1">Código<input required value={rascunho.codigo} disabled={!podeSalvar}
                  onChange={e => editar({ codigo: e.target.value })} /></label>
                <label className="span2">Título<input required value={rascunho.titulo} disabled={!podeSalvar}
                  onChange={e => editar({ titulo: e.target.value })} /></label>
                <label className="span1">Sistema<select value={rascunho.sistema} disabled={!podeSalvar}
                  onChange={e => editar({ sistema: e.target.value })}>
                  {SISTEMAS.map(s => <option key={s}>{s}</option>)}</select></label>
                <label className="span4">Sentença SQL (somente SELECT; use :param e :$CODCOLIGADA, :$CODFILIAL, :$CODUSUARIO)
                  <textarea ref={editor} rows={12} className="sql" value={rascunho.sentenca} readOnly={!podeEditar}
                    spellCheck={false} onChange={e => editar({ sentenca: e.target.value })} /></label>
                {podeSalvar && <label className="span4 check"><input type="checkbox" checked={rascunho.somente_coligada_atual}
                  onChange={e => editar({ somente_coligada_atual: e.target.checked })} />Exclusiva da coligada atual</label>}
                {parametros.map(p => (
                  <label key={p} className="span1">:{p}<input value={params[p] ?? ''}
                    onChange={e => { setParams({ ...params, [p]: e.target.value }); limparResultado() }} /></label>
                ))}
              </div>
              {alterado && (
                <div className="aviso consultas-aviso">
                  <span>{sel ? 'Alterações não salvas — executando o texto do editor' : 'Consulta nova, ainda não salva — executando o texto do editor'}</span>
                  {podeSalvar && <button className="pequeno" onClick={salvar}>Salvar</button>}
                </div>
              )}
              <div className="botoes" style={{ justifyContent: 'flex-start' }}>
                {pode('CONSULTAS_SQL', 'executar') && <button className="primario" onClick={executar}>Executar</button>}
                {podeSalvar && <button onClick={salvar} disabled={!alterado}>Salvar</button>}
                {sel && pode('CONSULTAS_SQL', 'incluir') && <button onClick={() => setComoNova({ codigo: '',
                  titulo: rascunho.titulo })}>Salvar como nova</button>}
                {sel && alterado && <button onClick={() => { setRascunho(daConsulta(sel)); limparResultado() }}>Descartar alterações</button>}
                {res && <><button onClick={() => exportar('xlsx')}>Excel</button><button onClick={() => exportar('pdf')}>PDF</button>
                  <button onClick={() => exportar('csv')}>CSV</button></>}
              </div>
              {info && <div className="muted">{info}</div>}
            </div>
          )}
          {erro && rascunho && <div className="erro" style={{ marginTop: 12 }}>{erro}</div>}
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
        </div>

        <PainelDicionario dic={dic} ativo={!!rascunho && podeEditar} onInserir={inserir} onExemplo={usarExemplo} />
      </div>

      {comoNova && (
        <Modal titulo="Salvar como nova consulta" estreito onFechar={() => setComoNova(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvarComoNova}>
            <p className="muted">A consulta atual continua como está. A nova recebe o SQL do editor com outro código.</p>
            <div className="form">
              <label className="span4">Novo código<input required autoFocus value={comoNova.codigo}
                onChange={e => setComoNova({ ...comoNova, codigo: e.target.value })} /></label>
              <label className="span4">Título<input required value={comoNova.titulo}
                onChange={e => setComoNova({ ...comoNova, titulo: e.target.value })} /></label>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setComoNova(null)}>Cancelar</button>
              <button type="submit" className="primario">Salvar como nova</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}

function PainelDicionario({ dic, ativo, onInserir, onExemplo }: {
  dic: Dicionario | null; ativo: boolean; onInserir: (t: string) => void; onExemplo: (sql: string) => void
}) {
  const [busca, setBusca] = useState('')
  const [abertos, setAbertos] = useState<Set<string>>(new Set())
  const [de, setDe] = useState('')
  const [para, setPara] = useState('')
  const [msgJoin, setMsgJoin] = useState('')

  const nomes = useMemo(() => new Set(dic?.modulos.flatMap(m => m.tabelas.map(t => t.nome)) ?? []), [dic])
  const termo = busca.trim().toLowerCase()
  const filtrado = useMemo(() => {
    if (!dic) return []
    if (!termo) return dic.modulos.map(m => ({ ...m, colunasPorTabela: {} as Record<string, Coluna[]> }))
    return dic.modulos.map(m => {
      const colunasPorTabela: Record<string, Coluna[]> = {}
      const tabelas = m.tabelas.filter(t => {
        const daTabela = t.nome.includes(termo) || t.descricao.toLowerCase().includes(termo)
        const cols = t.colunas.filter(c => c.nome.includes(termo) || c.descricao.toLowerCase().includes(termo))
        if (cols.length && !daTabela) colunasPorTabela[t.nome] = cols
        return daTabela || cols.length > 0
      })
      return { ...m, tabelas, colunasPorTabela }
    }).filter(m => m.tabelas.length > 0 || m.nome.toLowerCase().includes(termo))
  }, [dic, termo])

  const alternar = (chave: string) => {
    const novo = new Set(abertos)
    if (novo.has(chave)) novo.delete(chave); else novo.add(chave)
    setAbertos(novo)
  }

  const montarJoin = async () => {
    setMsgJoin('')
    try {
      const r = await api(`/consultas/dicionario/juncao?de=${encodeURIComponent(de)}&para=${encodeURIComponent(para)}`)
      onInserir(`\n${r.clausula}`)
      setMsgJoin(`Caminho: ${r.caminho.join(' → ')}`)
    } catch (e: any) { setMsgJoin(e.message) }
  }

  if (!dic) return <aside className="card dicionario"><div className="muted">Carregando o dicionário…</div></aside>
  const exemplos = EXEMPLOS.filter(x => x.exige.every(t => nomes.has(t)) && (!x.seguranca || dic.visoes_seguras))

  return (
    <aside className="card dicionario">
      <strong>Dicionário de dados</strong>
      <div className="muted">{dic.total_tabelas} tabelas e visões que você pode consultar{!ativo && ' · abra uma consulta para inserir no editor'}</div>
      <input placeholder="Buscar tabela, coluna ou descrição" value={busca} onChange={e => setBusca(e.target.value)} />
      <div className="dic-arvore">
        {filtrado.map(m => {
          const aberto = !!termo || abertos.has(m.chave)
          return (
            <div key={m.chave}>
              <button className="dic-no dic-modulo" onClick={() => alternar(m.chave)}>
                {aberto ? '▾' : '▸'} {m.nome} <span className="muted">({m.tabelas.length})</span></button>
              {aberto && m.tabelas.slice(0, termo ? 60 : undefined).map(t => {
                const chave = `${m.chave}.${t.nome}`
                const cols = m.colunasPorTabela[t.nome] ?? (abertos.has(chave) ? t.colunas : [])
                return (
                  <div key={t.nome} className="dic-tabela">
                    <div className="dic-linha">
                      <button className="dic-no" title="Mostrar colunas" onClick={() => alternar(chave)}>
                        {abertos.has(chave) || m.colunasPorTabela[t.nome] ? '▾' : '▸'}</button>
                      <button className="dic-no dic-nome" title={`${t.descricao}\nClique para inserir no editor`}
                        disabled={!ativo} onClick={() => onInserir(t.nome)}>{t.nome}{t.visao && <span className="muted"> visão</span>}</button>
                    </div>
                    <div className="dic-desc">{t.descricao}</div>
                    {cols.map(c => (
                      <button key={c.nome} className="dic-no dic-coluna" disabled={!ativo}
                        title={`${c.tipo}${c.nulo ? ' · aceita nulo' : ''}\n${c.descricao}`} onClick={() => onInserir(c.nome)}>
                        <span>{c.nome}</span> <span className="muted">{c.tipo}</span>
                        <span className="dic-desc">{c.descricao}</span>
                      </button>
                    ))}
                  </div>
                )
              })}
              {aberto && termo && m.tabelas.length > 60 && <div className="muted">… refine a busca ({m.tabelas.length} tabelas)</div>}
            </div>
          )
        })}
        {filtrado.length === 0 && <div className="muted">Nada encontrado.</div>}
      </div>

      <strong>Montar JOIN</strong>
      <datalist id="dic-tabelas">{[...nomes].sort().map(n => <option key={n} value={n} />)}</datalist>
      <div className="dic-join">
        <input list="dic-tabelas" placeholder="de (ex.: titulos)" value={de} onChange={e => setDe(e.target.value)} />
        <input list="dic-tabelas" placeholder="para (ex.: coligadas)" value={para} onChange={e => setPara(e.target.value)} />
        <button className="pequeno" disabled={!ativo || !de || !para} onClick={montarJoin}>Montar JOIN</button>
      </div>
      {msgJoin && <div className="muted">{msgJoin}</div>}

      <strong>Exemplos</strong>
      {exemplos.map(x => (
        <div key={x.titulo} className="dic-linha">
          <span>{x.titulo}</span>
          <button className="pequeno" disabled={!ativo} onClick={() => onExemplo(x.sql)}>Inserir</button>
        </div>
      ))}
    </aside>
  )
}
