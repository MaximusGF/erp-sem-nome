// Casca do app (navegação híbrida): trilho fixo com as áreas, painel contextual com os submódulos e telas da área
// escolhida, e barra superior com trilha (onde estou), favoritar, busca universal, atalhos, coligada/filial, avisos e
// perfil. Fica montada entre as telas: trocar de tela não recarrega o usuário nem fecha o menu. Só aparecem áreas e
// telas que o perfil do usuário pode consultar.
import { Component, createContext, ReactNode, Suspense, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { getFilial } from '../api'
import { carregarAparencia, mudarAparencia, useAparencia } from '../aparencia'
import { trocarColigada, trocarFilial, useAuth } from '../auth'
import { Area, AREAS, Local, localizar, NOME_CURTO, normalizar, SECOES } from '../navegacao'
import { registrarVisita, useFavoritos, useRecentes } from '../preferencias'
import { descartarAlteracoes, haAlteracoes } from '../protecao'
import Atalhos from './Atalhos'
import BuscaRapida from './BuscaRapida'
import { confirmar } from './Dialogo'
import Icone from './Icone'
import MenuPerfil from './MenuPerfil'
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

/** Nome para um campo que a tela deixou sem rótulo; null quando ele já tem nome (label, placeholder, title). */
function nomeDoContexto(el: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement): string | null {
  if (el.title || el.closest('label') || ('placeholder' in el && el.placeholder)) return null
  if (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) return null
  const celula = el.closest('td')
  if (celula) {  // campo dentro de tabela: o cabeçalho da coluna diz o que é
    const th = celula.closest('table')?.querySelectorAll('thead th')[(celula as HTMLTableCellElement).cellIndex]
    const coluna = th?.textContent?.trim()
    const linha = (celula.parentElement as HTMLTableRowElement | null)?.sectionRowIndex
    if (coluna) return linha != null ? `${coluna} (linha ${linha + 1})` : coluna
    if (el instanceof HTMLInputElement && el.type === 'checkbox') return `Selecionar linha ${linha != null ? linha + 1 : ''}`.trim()
  }
  if (el instanceof HTMLSelectElement) return el.options[0]?.text.trim() || 'Selecione uma opção'
  if (el instanceof HTMLInputElement) {
    if (el.type === 'month') return 'Mês de competência'
    if (el.type === 'date') return 'Data'
    if (el.type === 'number') return /^\d{4}$/.test(el.value) ? 'Ano' : 'Número'
    if (el.type === 'checkbox') return el.nextSibling?.textContent?.trim() || 'Marcar'
  }
  return 'Campo'
}

const editavel = (el: EventTarget | null) => el instanceof HTMLElement && (el.isContentEditable || ['INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName))
const AVISO_ALTERACOES = 'Há alterações não salvas nesta tela. Sair e descartá-las?'

export default function Casca({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const { me, pode } = useAuth()
  const [favoritos, alternarFavorito] = useFavoritos(me.usuario.id)
  const recentes = useRecentes(me.usuario.id)
  useLayoutEffect(() => carregarAparencia(me.usuario.id), [me.usuario.id])
  const aparencia = useAparencia()
  const recolhido = aparencia.painel === 'recolhido'
  // recolher/fixar o painel da área (botões no painel e no trilho, ou Ctrl+\); fica guardado nas preferências do usuário
  const alternarPainel = () => { mudarAparencia({ painel: recolhido ? 'fixo' : 'recolhido' }); setFlutuante(false) }
  const alternarRef = useRef(alternarPainel)
  alternarRef.current = alternarPainel
  const [busca, setBusca] = useState(false)
  const [gaveta, setGaveta] = useState(false)        // celular: menu inteiro em gaveta
  const [flutuante, setFlutuante] = useState(false)  // painel recolhido/tablet: aberto por cima do conteúdo

  const areas = useMemo(() => AREAS
    .map(a => ({ ...a, subs: a.subs.map(s => ({ ...s, telas: s.telas.filter(([, , recurso]) => pode(recurso)) })).filter(s => s.telas.length) }))
    .filter(a => a.subs.length), [me])
  const telas = useMemo(() => areas.flatMap(area => area.subs.flatMap(sub => sub.telas.map(tela => ({ area, sub, tela })))), [areas])

  const [pai, setPai] = useState<Pai | null>(null)
  const local = localizar(pathname) ?? (pai?.caminho === pathname ? localizar(pai.rota) : null)
  const areaDaRota = pathname.startsWith('/area/') ? pathname.split('/')[2] : local?.area.id ?? null
  const [painelArea, setPainelArea] = useState<string>(areaDaRota ?? 'inicio')
  const [filtro, setFiltro] = useState('')

  useEffect(() => { setPainelArea(areaDaRota ?? 'inicio') }, [pathname, areaDaRota])
  useEffect(() => {
    setGaveta(false)
    setFlutuante(false)
    setFiltro('')
    document.title = `${local && local.tela[0] === pathname ? local.tela[1] : pathname.startsWith('/area/')
      ? AREAS.find(a => a.id === areaDaRota)?.nome ?? 'Área' : pathname === '/' ? 'Início' : 'ERP'} · ERP Grupo IJP`
    if (local && local.tela[0] === pathname) registrarVisita(me.usuario.id, pathname)
  }, [pathname])

  useEffect(() => {
    const atalho = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setBusca(b => !b) }
      else if (e.key === '/' && !editavel(e.target) && !document.querySelector('[aria-modal="true"]')) { e.preventDefault(); setBusca(true) }
      else if (e.key === 'Escape' && !document.querySelector('[aria-modal="true"]')) { setFlutuante(false); setGaveta(false) }
      else if ((e.ctrlKey || e.metaKey) && e.key === '\\') { e.preventDefault(); alternarRef.current() }
    }
    window.addEventListener('keydown', atalho)
    return () => window.removeEventListener('keydown', atalho)
  }, [])

  // linhas e cartões clicáveis das telas viram alcançáveis pelo teclado (Tab + Enter/Espaço), sem mexer em cada tela;
  // e campo sem nome acessível (filtro solto, célula de tabela) ganha um rótulo tirado do contexto — rede de segurança
  // para leitores de tela; o ideal continua sendo o <label> na própria tela
  const conteudo = useRef<HTMLElement>(null)
  useEffect(() => {
    const raiz = conteudo.current
    if (!raiz) return
    let agendado = 0
    const marcar = () => {
      agendado = 0
      raiz.querySelectorAll<HTMLElement>('tr.clicavel:not([tabindex]), .kpi.clicavel:not([tabindex])').forEach(el => { el.tabIndex = 0 })
      raiz.querySelectorAll<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>(
        'input:not([type=hidden]):not([aria-label]):not([aria-labelledby]), select:not([aria-label]):not([aria-labelledby]), textarea:not([aria-label]):not([aria-labelledby])',
      ).forEach(el => { const nome = nomeDoContexto(el); if (nome) el.setAttribute('aria-label', nome) })
    }
    marcar()
    const obs = new MutationObserver(() => { if (!agendado) agendado = requestAnimationFrame(marcar) })
    obs.observe(raiz, { childList: true, subtree: true })
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement
      if ((e.key === 'Enter' || e.key === ' ') && alvo.matches?.('tr.clicavel, .kpi.clicavel')) { e.preventDefault(); alvo.click() }
    }
    raiz.addEventListener('keydown', tecla)
    return () => { obs.disconnect(); cancelAnimationFrame(agendado); raiz.removeEventListener('keydown', tecla) }
  }, [])

  // proteção contra perda de dados: link interno clicado com formulário alterado pede confirmação antes de sair
  const protegerLinks = (e: React.MouseEvent) => {
    const a = (e.target as HTMLElement).closest('a[href]') as HTMLAnchorElement | null
    if (!a || !haAlteracoes() || a.target === '_blank' || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return
    const destino = new URL(a.href, window.location.href)
    if (destino.origin !== window.location.origin || destino.pathname + destino.search === pathname + window.location.search) return
    e.preventDefault()
    e.stopPropagation()
    confirmar(AVISO_ALTERACOES).then(ok => { if (ok) { descartarAlteracoes(); navigate(destino.pathname + destino.search + destino.hash) } })
  }
  const podeSair = async () => {
    if (!haAlteracoes()) return true
    if (!(await confirmar(AVISO_ALTERACOES))) return false
    descartarAlteracoes()
    return true
  }

  const telaAtual = local && local.tela[0] === pathname ? local : null
  const valor: Navegacao = { areas, telas, favoritos, alternarFavorito, recentes, abrirBusca: () => setBusca(true) }
  const porRota = useMemo(() => new Map(telas.map(l => [l.tela[0], l])), [telas])
  const areaPainel = areas.find(a => a.id === painelArea) ?? null
  const q = normalizar(filtro.trim())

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

  const linkTela = (l: Local, icone?: 'estrela' | 'relogio') => (
    <NavLink key={(icone ?? '') + l.tela[0]} to={l.tela[0]} end>
      {icone && <Icone nome={icone} tamanho={15} cheio={icone === 'estrela'} />}
      <span>{l.tela[1]}{icone && <small>{l.area.nome}</small>}</span>
    </NavLink>
  )

  const painel = areaPainel ? (
    <>
      <div className="painel-cabecalho">
        <h2>{areaPainel.nome}</h2>
        <p>{areaPainel.resumo}</p>
        <NavLink to={`/area/${areaPainel.id}`} end className="painel-visao">Visão geral da área</NavLink>
      </div>
      <label className="painel-filtro">
        <span className="sr-only">Filtrar telas de {areaPainel.nome}</span>
        <Icone nome="busca" tamanho={15} />
        <input type="search" placeholder="Filtrar nesta área" value={filtro} onChange={e => setFiltro(e.target.value)} />
      </label>
      <nav className="painel-telas" aria-label={`Telas de ${areaPainel.nome}`}>
        {areaPainel.subs.map(s => {
          const visiveis = s.telas.filter(([, nome]) => !q || normalizar(`${nome} ${s.nome}`).includes(q))
          if (!visiveis.length) return null
          return (
            <div key={s.nome} role="group" aria-label={s.nome}>
              {areaPainel.subs.length > 1 && <div className="painel-sub">{s.nome}</div>}
              {visiveis.map(([rota, nome]) => <NavLink key={rota} to={rota} end>{nome}</NavLink>)}
            </div>
          )
        })}
        {q && !areaPainel.subs.some(s => s.telas.some(([, nome]) => normalizar(`${nome} ${s.nome}`).includes(q))) && (
          <p className="muted painel-vazio">Nada com “{filtro}” nesta área. <button className="link" onClick={() => setBusca(true)}>Buscar em todo o sistema</button></p>
        )}
      </nav>
    </>
  ) : (
    <>
      <div className="painel-cabecalho">
        <h2>Início</h2>
        <p>Seus atalhos. Escolha uma área no trilho ao lado para ver os submódulos e as telas.</p>
      </div>
      <nav className="painel-telas atalhos-painel" aria-label="Favoritos e recentes">
        <div className="painel-sub">Favoritos</div>
        {favoritos.map(r => porRota.get(r)).filter((l): l is Local => !!l).map(l => linkTela(l, 'estrela'))}
        {!favoritos.some(r => porRota.has(r)) && <p className="muted painel-vazio">Marque a estrela ao lado do nome de uma tela.</p>}
        <div className="painel-sub">Recentes</div>
        {recentes.map(r => porRota.get(r)).filter((l): l is Local => !!l).slice(0, 8).map(l => linkTela(l, 'relogio'))}
        {!recentes.some(r => porRota.has(r)) && <p className="muted painel-vazio">As telas que você abrir aparecem aqui.</p>}
      </nav>
    </>
  )

  return (
    <PaiCtx.Provider value={setPai}><NavCtx.Provider value={valor}>
      <div className={`casca${recolhido ? ' recolhido' : ''}`} onClickCapture={protegerLinks}>
        <a className="pular" href="#conteudo">Pular para o conteúdo</a>
        <div className={`navegacao${gaveta ? ' aberta' : ''}${flutuante ? ' flutuante' : ''}`}>
          <nav className="trilho" aria-label="Áreas do sistema">
            <NavLink to="/" end className="trilho-item" title="Início"><Icone nome="inicio" /><span>Início</span></NavLink>
            {(Object.keys(SECOES) as Area['secao'][]).map(secao => {
              const daSecao = areas.filter(a => a.secao === secao)
              if (!daSecao.length) return null
              return (
                <div key={secao} className="trilho-grupo" role="group" aria-label={SECOES[secao] || 'Pessoal'}>
                  {daSecao.map(a => (
                    <button key={a.id} className={`trilho-item${areaDaRota === a.id ? ' atual' : ''}${painelArea === a.id ? ' escolhida' : ''}`}
                      aria-pressed={painelArea === a.id} aria-controls="painel-contextual" title={a.nome}
                      onClick={() => { setPainelArea(a.id); setFlutuante(true); setFiltro('') }}>
                      <Icone nome={a.icone} /><span>{NOME_CURTO[a.id] ?? a.nome}</span>
                    </button>
                  ))}
                </div>
              )
            })}
            <button className="trilho-item trilho-alternar" onClick={alternarPainel} aria-pressed={!recolhido}
              title={recolhido ? 'Fixar o menu da área aberto (Ctrl+\\)' : 'Recolher o menu da área (Ctrl+\\)'}>
              <Icone nome={recolhido ? 'fixar' : 'recolher'} /><span>{recolhido ? 'Fixar menu' : 'Recolher'}</span>
            </button>
          </nav>
          <aside id="painel-contextual" className="painel" aria-label="Menu da área">
            <div className="painel-marca">
              <Link to="/" className="logo" aria-label="Início — Grupo IJP"><img src="/marca/logo-ijp-olive.png" alt="Grupo IJP" width={132} height={64} /></Link>
              <div className="painel-acoes">
                <button className="icone-botao painel-recolher" onClick={alternarPainel} aria-label="Recolher o menu da área" title="Recolher o menu da área (Ctrl+\)"><Icone nome="recolher" /></button>
                <button className="icone-botao painel-fixar" onClick={alternarPainel} aria-label="Fixar o menu da área aberto" title="Fixar o menu da área aberto (Ctrl+\)"><Icone nome="fixar" /></button>
                <button className="icone-botao painel-fechar" onClick={() => { setFlutuante(false); setGaveta(false) }} aria-label="Fechar menu da área"><Icone nome="fechar" /></button>
              </div>
            </div>
            {painel}
            <div className="painel-rodape so-celular-bloco">{seletores}</div>
          </aside>
        </div>
        {(gaveta || flutuante) && <div className="navegacao-fundo" onClick={() => { setGaveta(false); setFlutuante(false) }} aria-hidden="true" />}

        <div className="principal">
          <header className="barra-topo">
            <button className="icone-botao so-celular" onClick={() => setGaveta(true)} aria-label="Abrir menu"><Icone nome="menu" /></button>
            <Link to="/" className="logo-topo" aria-label="Início — Grupo IJP"><img src="/marca/logo-ijp-olive.png" alt="Grupo IJP" width={120} height={58} /></Link>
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
              <button className="barra-busca" onClick={() => setBusca(true)} aria-label="Buscar telas e registros (Ctrl+K)"><Icone nome="busca" /><span>Buscar telas, clientes, produtos…</span><kbd>Ctrl K</kbd></button>
              <Atalhos telas={telas} favoritos={favoritos} recentes={recentes} />
              <span className="so-desktop">{seletores}</span>
              <Notificacoes />
              <MenuPerfil antesDeSair={podeSair} />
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
