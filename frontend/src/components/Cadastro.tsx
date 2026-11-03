import { useCallback, useEffect, useState } from 'react'
import { api, apiLista } from '../api'
import Modal from './Modal'
import Paginador, { TAMANHO_PAGINA } from './Paginador'

export type Opcao = { value: string; label: string }

export type Campo = {
  key: string
  label: string
  tipo?: 'text' | 'number' | 'checkbox' | 'select' | 'date'
  opcoes?: Opcao[]
  /** carrega as opções de um endpoint (value = id) */
  fonte?: { endpoint: string; rotulo: (x: any) => string; valor?: (x: any) => string }
  obrigatorio?: boolean
  numerico?: boolean // select cujo valor deve ir como número
  span?: 1 | 2 | 3 | 4
  ajuda?: string
}

export type Coluna = {
  key: string
  label: string
  num?: boolean
  formato?: (v: any, row: any) => React.ReactNode
}

type Props = {
  titulo: string
  endpoint: string
  colunas: Coluna[]
  campos: Campo[]
  padrao: Record<string, any>
  semBusca?: boolean
  acoes?: (row: any, recarregar: () => void) => React.ReactNode
  somenteLeitura?: (row: any) => boolean
}

export function useOpcoes(campos: Campo[]) {
  const [opcoes, setOpcoes] = useState<Record<string, Opcao[]>>({})
  useEffect(() => {
    campos.filter(c => c.fonte).forEach(c => {
      // listas do servidor têm teto (200 por padrão): as opções pedem o máximo (1000)
      const sep = c.fonte!.endpoint.includes('?') ? '&' : '?'
      api<any[]>(`${c.fonte!.endpoint}${sep}limite=1000`).then(lista => setOpcoes(o => ({
        ...o,
        [c.key]: lista.map(x => ({ value: c.fonte!.valor ? c.fonte!.valor(x) : String(x.id), label: c.fonte!.rotulo(x) })),
      }))).catch(() => undefined)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return opcoes
}

/** Tela genérica de cadastro: lista com busca + formulário em modal. */
export default function Cadastro({ titulo, endpoint, colunas, campos, padrao, semBusca, acoes, somenteLeitura }: Props) {
  const [linhas, setLinhas] = useState<any[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [busca, setBusca] = useState('')
  const [editando, setEditando] = useState<Record<string, any> | null>(null)
  const [erro, setErro] = useState('')
  const opcoes = useOpcoes(campos)

  // paginação no servidor (X-Total-Count); a busca vai como q
  const carregar = useCallback(() => {
    apiLista(endpoint, { limite: TAMANHO_PAGINA, offset, q: busca || undefined })
      .then(p => { setLinhas(p.itens); setTotal(p.total) }).catch(e => setErro(e.message))
  }, [endpoint, busca, offset])

  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { setOffset(0) }, [endpoint, busca])

  const base = endpoint.split('?')[0]

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editando) return
    const corpo: Record<string, any> = {}
    for (const c of campos) {
      const v = editando[c.key]
      if (c.tipo === 'number') corpo[c.key] = v === '' || v == null ? (c.obrigatorio ? 0 : null) : Number(v)
      else if (c.tipo === 'checkbox') corpo[c.key] = !!v
      else if (c.numerico || c.fonte) corpo[c.key] = v === '' || v == null ? null : Number(v)
      else corpo[c.key] = v === '' ? null : v
    }
    try {
      setErro('')
      if (editando.id) await api(`${base}/${editando.id}`, { method: 'PUT', body: corpo })
      else await api(base, { body: corpo })
      setEditando(null)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const excluir = async () => {
    if (!editando?.id || !confirm('Excluir este registro?')) return
    try {
      await api(`${base}/${editando.id}`, { method: 'DELETE' })
      setEditando(null)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const set = (k: string, v: any) => setEditando(prev => ({ ...prev!, [k]: v }))
  const rotuloOpcao = (c: Campo, v: any) => (c.opcoes ?? opcoes[c.key] ?? []).find(o => o.value === String(v))?.label
  const bloqueado = editando && somenteLeitura ? somenteLeitura(editando) : false

  return (
    <>
      <div className="topo">
        <h1>{titulo}</h1>
        <button className="primario" onClick={() => { setErro(''); setEditando({ ...padrao }) }}>Novo</button>
      </div>
      {!semBusca && (
        <div className="filtros">
          <input placeholder="Buscar…" value={busca} onChange={e => setBusca(e.target.value)} />
        </div>
      )}
      {erro && !editando && <div className="erro">{erro}</div>}
      <div className="tabela">
        <table>
          <thead>
            <tr>{colunas.map(c => <th key={c.key} className={c.num ? 'num' : ''}>{c.label}</th>)}{acoes && <th />}</tr>
          </thead>
          <tbody>
            {linhas.map(l => (
              <tr key={l.id ?? l.uf ?? l.chave} className="clicavel" onClick={() => { setErro(''); setEditando({ ...l }) }}>
                {colunas.map(c => {
                  const campo = campos.find(x => x.key === c.key)
                  const valor = c.formato ? c.formato(l[c.key], l) : (campo && (campo.fonte || campo.opcoes))
                    ? rotuloOpcao(campo, l[c.key]) ?? '' : String(l[c.key] ?? '')
                  return <td key={c.key} className={c.num ? 'num' : ''}>{valor}</td>
                })}
                {acoes && <td className="acoes" onClick={e => e.stopPropagation()}>{acoes(l, carregar)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
        {linhas.length === 0 && <div className="vazio">Nenhum registro encontrado.</div>}
      </div>
      <Paginador total={total} limite={TAMANHO_PAGINA} offset={offset} onMudar={setOffset} />

      {editando && (
        <Modal titulo={editando.id ? `Editar — ${titulo}` : `Novo — ${titulo}`} onFechar={() => setEditando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <fieldset disabled={bloqueado} className="sem-borda">
              <div className="form">
                {campos.map(c => (
                  <label key={c.key} className={`span${c.span ?? 2}${c.tipo === 'checkbox' ? ' check' : ''}`} title={c.ajuda}>
                    {c.tipo === 'checkbox' ? (
                      <><input type="checkbox" checked={!!editando[c.key]} onChange={e => set(c.key, e.target.checked)} />{c.label}</>
                    ) : (
                      <>
                        {c.label}{c.obrigatorio && ' *'}
                        {c.tipo === 'select' || c.fonte ? (
                          <select value={editando[c.key] ?? ''} required={c.obrigatorio} onChange={e => set(c.key, e.target.value)}>
                            <option value="" />
                            {(c.opcoes ?? opcoes[c.key] ?? []).map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                          </select>
                        ) : (
                          <input
                            type={c.tipo ?? 'text'}
                            step={c.tipo === 'number' ? 'any' : undefined}
                            required={c.obrigatorio}
                            value={editando[c.key] ?? ''}
                            onChange={e => set(c.key, e.target.value)}
                          />
                        )}
                      </>
                    )}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="botoes">
              {editando.id && !bloqueado && <button type="button" className="perigo" onClick={excluir}>Excluir</button>}
              <button type="button" onClick={() => setEditando(null)}>Fechar</button>
              {!bloqueado && <button type="submit" className="primario">Salvar</button>}
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
