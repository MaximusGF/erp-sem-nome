// Casca do app: menu lateral por áreas e submódulos, barra superior com trilha (onde estou), favoritos, busca rápida,
// coligada/filial e avisos. Fica montada entre as telas: trocar de tela não recarrega o usuário nem fecha o menu.
import { Component, createContext, ReactNode, Suspense, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { getFilial, sair } from '../api'
import { trocarColigada, trocarFilial, useAuth } from '../auth'
import { Area, AREAS, Local, localizar, SECOES } from '../navegacao'
import { registrarVisita, useFavoritos, useRecentes } from '../preferencias'
import BuscaRapida from './BuscaRapida'
import Icone from './Icone'
import Notificacoes from './Notificacoes'

type Navegacao = { areas: Area[]; telas: Local[]; favoritos: string[]; alternarFavorito: (rota: string) => void; recentes: string[];
  abrirBusca: () => void }
const NavCtx = createContext<Navegacao | null>(null)

/** Áreas e telas que o perfil do usuário enxerga, favoritos e recentes. */
export function useNavegacao(): Navegacao {
  const c = useContext(NavCtx)
  if (!c) throw new Error('useNavegacao fora da casca')
  return c
}

type Pai = { caminho: string; rota: string }
const PaiCtx = createContext<(p: Pai | null) => void>(() => {})

/** Tela de detalhe que não está no menu (ex.: /movimentos/12) diz a qual lista pertence, para a trilha e o menu apontarem para ela. */
export function useTelaPai(rota: string | null) {
  const definir = useContext(PaiCtx)
  const { pathname } = useLocation()
  useEffect(() => {
    definir(rota ? { caminho: pathname, rota } : null)
    return () => definir(null)
  }, [rota, pathname])  // eslint-disable-line react-hooks/exhaustive-deps
}

export function Carregando() {
  return <div className="esqueleto" role="status" aria-label="Carregando"><i /><i /><i /></div>
}

/** Falha ao abrir uma tela (ex.: versão nova publicada): mostra o erro e oferece recarregar, sem derrubar o menu. */
class Protecao extends Component<{ chave: string; children: ReactNode }, { erro: string | null }> {
  state = { erro: null as string | null }
  static getDerivedStateFromError(e: Error) { return { erro: e.message || 'Erro ao abrir a tela' } }
  componentDidUpdate(anterior: { chave: string }) { if (anterior.chave !== this.props.chave && this.state.erro) this.setState({ erro: null }) }
  render() {
    if (!this.state.erro) return this.props.children
    return <div className="erro">Não foi possível abrir esta tela: {this.state.erro}
      <div className="botoes" style={{ justifyContent: 'flex-start' }}><button onClick={() => window.location.reload()}>Recarregar</button></div></div>
  }
}

const editavel = (el: EventTarget | null) => el instanceof HTMLElement && (el.isContentEditable || ['INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName))

export default function Casca({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const { me, pode } = useAuth()
  const [favoritos, alternarFavorito] = useFavoritos(me.usuario.id)
  const recentes = useRecentes(me.usuario.id)
  const [busca, setBusca] = useState(false)
  const [gaveta, setGaveta] = useState(false)

  const areas = useMemo(() => AREAS
    .map(a => ({ ...a, subs: a.subs.map(s => ({ ...s, telas: s.telas.filter(([, , recurso]) => pode(recurso)) })).filter(s => s.telas.length) }))
    .filter(a => a.subs.length), [me])
  const telas = useMemo(() => areas.flatMap(area => area.subs.flatMap(sub => sub.telas.map(tela => ({ area, sub, tela })))), [areas])

  const [pai, setPai] = useState<Pai | null>(null)
  const local = localizar(pathname) ?? (pai?.caminho === pathname ? localizar(pai.rota) : null)
  const areaDaRota = pathname.startsWith('/area/') ? pathname.split('/')[2] : local?.area.id ?? null
  const [aberta, setAberta] = useState<string | null>(areaDaRota)

  useEffect(() => { if (areaDaRota) setAberta(areaDaRota) }, [pathname, areaDaRota])
  useEffect(() => {
    setGaveta(false)
    document.title = `${local && local.tela[0] === pathname ? local.tela[1] : pathname.startsWith('/area/')
      ? AREAS.find(a => a.id === areaDaRota)?.nome ?? 'Área' : pathname === '/' ? 'Início' : 'ERP'} · ERP Grupo IJP`
    if (local && local.tela[0] === pathname) registrarVisita(me.usuario.id, pathname)
  }, [pathname])

  useEffect(() => {
    const atalho = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setBusca(b => !b) }
      else if (e.key === '/' && !editavel(e.target) && !document.querySelector('[aria-modal="true"]')) { e.preventDefault(); setBusca(true) }
    }
    window.addEventListener('keydown', atalho)
    return () => window.removeEventListener('keydown', atalho)
  }, [])

  // linhas e cartões clicáveis das telas viram alcançáveis pelo teclado (Tab + Enter/Espaço), sem mexer em cada tela
  const conteudo = useRef<HTMLElement>(null)
  useEffect(() => {
    const raiz = conteudo.current
    if (!raiz) return
    const marcar = () => raiz.querySelectorAll<HTMLElement>('tr.clicavel:not([tabindex]), .kpi.clicavel:not([tabindex])').forEach(el => { el.tabIndex = 0 })
    marcar()
    const obs = new MutationObserver(marcar)
    obs.observe(raiz, { childList: true, subtree: true })
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement
      if ((e.key === 'Enter' || e.key === ' ') && alvo.matches?.('tr.clicavel, .kpi.clicavel')) { e.preventDefault(); alvo.click() }
    }
    raiz.addEventListener('keydown', tecla)
    return () => { obs.disconnect(); raiz.removeEventListener('keydown', tecla) }
  }, [])

  const porRota = useMemo(() => new Map(telas.map(l => [l.tela[0], l])), [telas])
  const favoritasVisiveis = favoritos.map(r => porRota.get(r)).filter((l): l is Local => !!l)
  const telaAtual = local && local.tela[0] === pathname ? local : null
  const valor: Navegacao = { areas, telas, favoritos, alternarFavorito, recentes, abrirBusca: () => setBusca(true) }

  const seletores = <>
    {me.coligadas.length > 1 && (
      <select value={me.coligada.id} onChange={e => trocarColigada(e.target.value)} aria-label="Coligada">
        {me.coligadas.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.nome}</option>)}
      </select>
    )}
    <select value={getFilial() ?? ''} onChange={e => trocarFilial(e.target.value)} aria-label="Filial">
      <option value="">Todas as filiais</option>
      {me.filiais.map(f => <option key={f.id} value={f.id}>{f.codigo} - {f.nome}</option>)}
    </select>
  </>

  return (
    <PaiCtx.Provider value={setPai}><NavCtx.Provider value={valor}>
      <div className="casca">
        <a className="pular" href="#conteudo">Pular para o conteúdo</a>
        <aside className={`lateral${gaveta ? ' aberta' : ''}`} aria-label="Navegação principal">
          <div className="lateral-topo">
            <Link to="/" className="logo" aria-label="Início — Grupo IJP"><img src="/marca/logo-ijp-olive.png" alt="Grupo IJP" width={150} height={73} /></Link>
          </div>
          <button className="lateral-busca" onClick={() => setBusca(true)}><Icone nome="busca" /><span>Buscar tela</span><kbd>Ctrl K</kbd></button>
          <nav>
            <NavLink to="/" end className="lateral-item"><Icone nome="inicio" />Início</NavLink>
            {favoritasVisiveis.length > 0 && <>
              <div className="lateral-secao">Favoritos</div>
              <div className="lateral-favoritos">{favoritasVisiveis.map(l => <NavLink key={l.tela[0]} to={l.tela[0]} end><Icone nome="estrela" tamanho={15} cheio />{l.tela[1]}</NavLink>)}</div>
            </>}
            {(Object.keys(SECOES) as Area['secao'][]).map(secao => {
              const daSecao = areas.filter(a => a.secao === secao)
              if (!daSecao.length) return null
              return (
                <div key={secao}>
                  {SECOES[secao] && <div className="lateral-secao">{SECOES[secao]}</div>}
                  {daSecao.map(a => (
                    <div key={a.id}>
                      <button className="lateral-area" aria-expanded={aberta === a.id} aria-controls={`menu-${a.id}`}
                        onClick={() => setAberta(aberta === a.id ? null : a.id)}>
                        <Icone nome={a.icone} />{a.nome}<span className="seta"><Icone nome="seta" tamanho={14} /></span>
                      </button>
                      {aberta === a.id && (
                        <div className="lateral-subs" id={`menu-${a.id}`}>
                          <NavLink to={`/area/${a.id}`} end className="visao">Visão geral da área</NavLink>
                          {a.subs.map(s => (
                            <div key={s.nome} role="group" aria-label={s.nome}>
                              {a.subs.length > 1 && <div className="lateral-sub">{s.nome}</div>}
                              {s.telas.map(([rota, nome]) => <NavLink key={rota} to={rota} end>{nome}</NavLink>)}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )
            })}
          </nav>
          <div className="lateral-rodape">
            <div><strong>{me.usuario.nome}</strong>{me.usuario.admin ? 'Administrador' : me.coligada.nome}</div>
            <button className="icone-botao" onClick={() => { sair(); navigate('/login') }} aria-label="Sair" title="Sair"><Icone nome="sair" /></button>
          </div>
          <div className="lateral-rodape so-celular-bloco">{seletores}</div>
        </aside>
        {gaveta && <div className="lateral-fundo" onClick={() => setGaveta(false)} aria-hidden="true" />}

        <div className="principal">
          <header className="barra-topo">
            <button className="icone-botao so-celular" onClick={() => setGaveta(true)} aria-label="Abrir menu"><Icone nome="menu" /></button>
            <nav aria-label="Você está em">
              <ol className="trilha">
                <li>{pathname === '/' ? <span aria-current="page">Início</span> : <Link to="/">Início</Link>}</li>
                {(local || areaDaRota) && (() => {
                  const area = local?.area ?? AREAS.find(a => a.id === areaDaRota)
                  if (!area) return null
                  const naArea = pathname === `/area/${area.id}`
                  return <>
                    <li>{naArea ? <span aria-current="page">{area.nome}</span> : <Link to={`/area/${area.id}`}>{area.nome}</Link>}</li>
                    {local && !naArea && local.sub.nome !== local.tela[1] && <li><span>{local.sub.nome}</span></li>}
                    {local && !naArea && <li>{telaAtual ? <span aria-current="page">{local.tela[1]}</span>
                      : <span><Link to={local.tela[0]}>{local.tela[1]}</Link> · detalhe</span>}</li>}
                  </>
                })()}
              </ol>
            </nav>
            {telaAtual && (
              <button className="favoritar" onClick={() => alternarFavorito(telaAtual.tela[0])} aria-pressed={favoritos.includes(telaAtual.tela[0])}
                title={favoritos.includes(telaAtual.tela[0]) ? 'Tirar dos favoritos' : 'Adicionar aos favoritos'}
                aria-label={favoritos.includes(telaAtual.tela[0]) ? 'Tirar dos favoritos' : 'Adicionar aos favoritos'}>
                <Icone nome="estrela" cheio={favoritos.includes(telaAtual.tela[0])} />
              </button>
            )}
            <div className="barra-acoes">
              <button className="barra-busca" onClick={() => setBusca(true)} aria-label="Buscar tela (Ctrl+K)"><Icone nome="busca" /><span>Buscar tela…</span><kbd>Ctrl K</kbd></button>
              {seletores}
              <Notificacoes />
            </div>
          </header>
          <main id="conteudo" className="conteudo" ref={conteudo} tabIndex={-1}>
            <Protecao chave={pathname}><Suspense fallback={<Carregando />}>{children}</Suspense></Protecao>
          </main>
        </div>
        {busca && <BuscaRapida telas={telas} areas={areas} favoritos={favoritos} recentes={recentes} onFechar={() => setBusca(false)} />}
      </div>
    </NavCtx.Provider></PaiCtx.Provider>
  )
}
