import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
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
  /** título do bloco a que o campo pertence; o título aparece antes do primeiro campo de cada bloco */
  grupo?: string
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
  /** quando um campo muda, a tela pode completar outros (ex.: filial puxa a raiz do CNPJ da coligada; CEP traz o
   *  endereço). Pode devolver uma Promise: o resultado entra se o campo ainda tiver o mesmo valor quando ela voltar. */
  aoMudar?: (campo: string, valor: any, registro: Record<string, any>) => Patch | Promise<Patch> | undefined
  /** orientação sobre a lista, logo abaixo do título (ex.: qual empresa a lista mostra) */
  aviso?: React.ReactNode
  /** conferência antes de enviar, com mensagem que explica o que fazer (o backend continua validando) */
  validar?: (registro: Record<string, any>) => string | null
  /** endereço para incluir um registro novo quando não é o `endpoint` (ex.: filial de outra coligada) */
  enderecoCriacao?: (registro: Record<string, any>) => string
  /** depois de salvar com sucesso (o registro devolvido pela API e se era novo) */
  aoSalvar?: (registro: any, novo: boolean) => void
}
type Patch = Record<string, any> | undefined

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
export default function Cadastro({ titulo, endpoint, colunas, campos, padrao, semBusca, acoes, somenteLeitura, aoMudar, aviso, validar, enderecoCriacao, aoSalvar }: Props) {
  const [linhas, setLinhas] = useState<any[] | null>(null)
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  // a busca pode vir no endereço (?q=…), por exemplo de um resultado da busca universal
  const [params] = useSearchParams()
  const [busca, setBusca] = useState(() => params.get('q') ?? '')
  const [termo, setTermo] = useState(() => params.get('q') ?? '')  // a busca vai ao servidor só quando o usuário para de digitar
  useEffect(() => { const q = params.get('q'); if (q != null) { setBusca(q); setTermo(q) } }, [params])
  const [editando, setEditando] = useState<Record<string, any> | null>(null)
  const [confirmarExclusao, setConfirmarExclusao] = useState(false)
  const [erro, setErro] = useState('')
  const opcoes = useOpcoes(campos)

  useEffect(() => { const t = window.setTimeout(() => { setTermo(busca.trim()); setOffset(0) }, 300); return () => window.clearTimeout(t) }, [busca])

  // paginação no servidor (X-Total-Count); a busca vai como q
  const carregar = useCallback(() => {
    apiLista(endpoint, { limite: TAMANHO_PAGINA, offset, q: termo || undefined })
      .then(p => { setLinhas(p.itens); setTotal(p.total) }).catch(e => { setLinhas(l => l ?? []); setErro(e.message) })
  }, [endpoint, termo, offset])

  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { setOffset(0) }, [endpoint, busca])

  const base = endpoint.split('?')[0]

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editando) return
    const problema = validar?.(editando)
    if (problema) { setErro(problema); return }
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
      const salvo = editando.id ? await api(`${base}/${editando.id}`, { method: 'PUT', body: corpo })
        : await api(enderecoCriacao?.(editando) ?? base, { body: corpo })
      aoSalvar?.(salvo, !editando.id)
      setEditando(null)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const excluir = async () => {
    if (!editando?.id) return
    if (!confirmarExclusao) { setConfirmarExclusao(true); return }  // segundo clique confirma (no próprio modal)
    try {
      await api(`${base}/${editando.id}`, { method: 'DELETE' })
      setEditando(null)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const editandoRef = useRef(editando)
  editandoRef.current = editando
  const set = (k: string, v: any) => {
    const novo = { ...editandoRef.current!, [k]: v }
    const extra = aoMudar?.(k, v, novo)
    if (extra instanceof Promise) {
      setEditando(novo)
      extra.then(p => { if (p) setEditando(atual => (atual && atual[k] === v ? { ...atual, ...p } : atual)) }).catch(() => undefined)
    } else setEditando({ ...novo, ...(extra ?? {}) })
  }
  const abrir = (registro: Record<string, any>) => { setErro(''); setConfirmarExclusao(false); setEditando(registro) }
  const rotuloOpcao = (c: Campo, v: any) => (c.opcoes ?? opcoes[c.key] ?? []).find(o => o.value === String(v))?.label
  const bloqueado = editando && somenteLeitura ? somenteLeitura(editando) : false

  return (
    <>
      <div className="topo">
        <h1>{titulo}</h1>
        {linhas && <span className="contagem">{total} registro{total === 1 ? '' : 's'}</span>}
        <button className="primario" onClick={() => abrir({ ...padrao })}>Novo</button>
      </div>
      {aviso && <div className="info">{aviso}</div>}
      {!semBusca && (
        <div className="filtros">
          <input type="search" placeholder="Buscar…" aria-label={`Buscar em ${titulo}`} value={busca} onChange={e => setBusca(e.target.value)} />
        </div>
      )}
      {erro && !editando && <div className="erro">{erro}</div>}
      <div className="tabela">
        <table>
          <thead>
            <tr>{colunas.map(c => <th key={c.key} className={c.num ? 'num' : ''}>{c.label}</th>)}{acoes && <th />}</tr>
          </thead>
          <tbody>
            {(linhas ?? []).map(l => (
              <tr key={l.id ?? l.uf ?? l.chave} className="clicavel" onClick={() => abrir({ ...l })}>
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
        {linhas === null && <div style={{ padding: 16 }}><div className="esqueleto" role="status" aria-label="Carregando"><i /><i /><i /></div></div>}
        {linhas?.length === 0 && <div className="vazio">{termo ? `Nada encontrado para “${termo}”.` : 'Nenhum registro ainda. Use “Novo” para incluir o primeiro.'}</div>}
      </div>
      <Paginador total={total} limite={TAMANHO_PAGINA} offset={offset} onMudar={setOffset} />

      {editando && (
        <Modal titulo={editando.id ? `Editar — ${titulo}` : `Novo — ${titulo}`} onFechar={() => setEditando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <fieldset disabled={bloqueado} className="sem-borda">
              <div className="form">
                {campos.map((c, i) => (
                  <Fragment key={c.key}>
                  {c.grupo && c.grupo !== campos[i - 1]?.grupo && <div className="grupo-form">{c.grupo}</div>}
                  <label className={`span${c.span ?? 2}${c.tipo === 'checkbox' ? ' check' : ''}`}>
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
                    {c.ajuda && <small style={{ fontWeight: 400 }}>{c.ajuda}</small>}
                  </label>
                  </Fragment>
                ))}
              </div>
            </fieldset>
            {campos.some(c => c.obrigatorio) && !bloqueado && <p className="muted" style={{ margin: '12px 0 0' }}>* campo obrigatório</p>}
            <div className="botoes">
              {editando.id && !bloqueado && <button type="button" className="perigo" onClick={excluir}>{confirmarExclusao ? 'Confirmar exclusão' : 'Excluir'}</button>}
              <button type="button" onClick={() => setEditando(null)}>Fechar</button>
              {!bloqueado && <button type="submit" className="primario">Salvar</button>}
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
