// claude-2 — Studio: editor da cena. Árvore à esquerda (Imóvel › Pavimento › Ambiente › Grupo › Objeto › Componente),
// cena 3D no centro com alças de mover/girar, propriedades à direita (posição e giro digitados em mm e graus, passo
// fino, dimensões, material por parte). Cada ação é um comando com versão; desfazer/refazer exatos; um arraste
// inteiro vira uma ação. Quem só pode ver (convidado para ver, versão salva, projeto arquivado) navega sem alterar.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, getColigada, getFilial, getToken } from '../api'
import Modal from '../components/Modal'
import { EditorCena, NOMES_MODELOS, PADRAO, ROTULO_SLOT, grausDeQ, qDeGraus, type Componente, type No, type Selecao } from './studio_cena'

const S = '/studio'
const novoId = () => (crypto.randomUUID?.() ?? `${Date.now()}${Math.random()}`).replace(/[^a-z0-9]/gi, '')
const fmt = (n: number, d = 1) => (Math.round(n * 10 ** d) / 10 ** d).toString().replace('.', ',')
const num = (s: string) => Number(String(s).replace(',', '.'))
const ROTULO_TIPO: Record<string, string> = { IMOVEL: 'Imóvel', PAVIMENTO: 'Pavimento', AMBIENTE: 'Ambiente', GRUPO: 'Grupo', OBJETO: 'Objeto', ABERTURA: 'Abertura' }
const ROTULO_ABERTURA: Record<string, string> = { PORTA: 'Porta', JANELA: 'Janela', PASSAGEM: 'Passagem' }
const DIM_ABERTURA: Record<string, number[]> = { PORTA: [800, 40, 2100], JANELA: [1200, 40, 1200], PASSAGEM: [900, 40, 2100] }
const arred = (v: number) => Math.round(v * 10) / 10
const PASSOS_MM = [0, 1, 5, 10, 50, 100]
const PASSOS_GRAUS = [0, 0.1, 1, 5, 15, 45, 90]

async function baixarModelo(produtoId: number) {
  const h: Record<string, string> = { Authorization: `Bearer ${getToken()}` }
  const col = getColigada(), fil = getFilial()
  if (col) h['X-Coligada-Id'] = col
  if (fil) h['X-Filial-Id'] = fil
  const r = await fetch(`/api/ambientes3d/produtos/${produtoId}/modelo.glb`, { headers: h })
  if (!r.ok) throw new Error('Modelo 3D indisponível')
  return r.arrayBuffer()
}

/** Campo numérico que só grava ao confirmar (Enter ou sair do campo) — digitar não dispara um comando por tecla. */
function Numero({ valor, rotulo, unidade, passo, desabilitado, aoMudar }: { valor: number; rotulo: string; unidade: string; passo: number; desabilitado?: boolean; aoMudar: (v: number) => void }) {
  const [t, setT] = useState(fmt(valor, 2))
  useEffect(() => { setT(fmt(valor, 2)) }, [valor])
  const confirmar = () => { const v = num(t); if (Number.isFinite(v) && Math.abs(v - valor) > 1e-9) aoMudar(v); else setT(fmt(valor, 2)) }
  return <label className="stu-num">{rotulo}<span><input inputMode="decimal" value={t} disabled={desabilitado} onChange={e => setT(e.target.value)}
    onBlur={confirmar} onKeyDown={e => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur()
      if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); const v = num(t) + (e.key === 'ArrowUp' ? 1 : -1) * (passo || 1); setT(fmt(v, 2)); aoMudar(v) } }} />
    <small>{unidade}</small></span></label>
}

export default function EditorStudio() {
  const { id } = useParams()
  const [projeto, setProjeto] = useState<any>(null)
  const [dados, setDados] = useState<{ revisao: any; nos: No[]; editavel: boolean } | null>(null)
  const [sel, setSel] = useState<Selecao>(null)
  const [erro, setErro] = useState('')
  const [modo, setModo] = useState<'translate' | 'rotate'>('translate')
  const [passoMm, setPassoMm] = useState(10)
  const [passoGraus, setPassoGraus] = useState(1)
  const [abertos, setAbertos] = useState<Set<string>>(new Set())
  const [modal, setModal] = useState<null | 'ambiente' | 'objeto' | 'importar' | 'versao'>(null)
  const [comps, setComps] = useState<Record<string, Componente[]>>({})
  const [cortar, setCortar] = useState(true)
  const [planta, setPlanta] = useState(false)
  const host = useRef<HTMLDivElement>(null)
  const ed = useRef<EditorCena | null>(null)
  const estado = useRef<{ versao: number; rev: number; editavel: boolean }>({ versao: 0, rev: 0, editavel: false })

  const carregar = useCallback(async () => {
    try {
      const p = await api<any>(`${S}/projetos/${id}`)
      setProjeto(p)
      const c = await api<any>(`${S}/revisoes/${p.revisao_atual.id}/cena`)
      estado.current = { versao: c.revisao.versao_cena, rev: c.revisao.id, editavel: c.editavel }
      setDados(c); setErro('')
    } catch (e: any) { setErro(e.message) }
  }, [id])
  useEffect(() => { carregar() }, [carregar])

  // o palco nasce quando os dados chegam e morre ao sair da tela
  useEffect(() => () => { ed.current?.destruir(); ed.current = null }, [])
  useEffect(() => {
    if (!dados || !host.current) return
    if (!ed.current) {
      const e = new EditorCena(host.current); ed.current = e
      e.obterModelo = baixarModelo
      e.aoSelecionar = s => setSel(s)
      e.aoSoltar = (s, posicao_mm, rotacao_q) => {
        if (!s) return
        if (s.componente) comando('componente.ajustar', { chave: s.chave, componente: s.componente, alteracoes: { posicao_mm, rotacao_q } })
        else comando('no.transformar', { chave: s.chave, posicao_mm, rotacao_q })
      }
      // parede arrastada: deslocamento (perpendicular) e/ou nova altura, cada um vira um comando
      e.aoSoltarParede = (s, d) => {
        if (s?.parede == null) return
        const amb = e.nos.get(s.chave)
        if (!amb) return
        const cfg = (amb.propriedades.paredes ?? [])[s.parede] ?? {}, H = cfg.altura_mm ?? amb.propriedades.pe_direito_mm ?? 2700
        const desl = arred(d.deslocamento_mm), alt = arred(d.altura_mm)
        let mudou = false
        if (Math.abs(desl) >= 0.5) { comando('parede.mover', { chave: s.chave, parede: s.parede, deslocamento_mm: desl }); mudou = true }
        if (Math.abs(alt - H) >= 0.5) { comando('parede.ajustar', { chave: s.chave, parede: s.parede, altura_mm: alt }); mudou = true }
        if (!mudou) e.montar([...e.nos.values()])
      }
      e.aoSoltarAbertura = (s, d) => {
        if (s) comando('no.propriedades', { chave: s.chave, propriedades: { distancia_mm: arred(d.distancia_mm), peitoril_mm: arred(d.peitoril_mm) } })
      }
      new ResizeObserver(() => e.ajustar()).observe(host.current)
      e.montar(dados.nos); e.enquadrar()
    } else ed.current.montar(dados.nos)
    ed.current.alcas.enabled = dados.editavel
    const c: Record<string, Componente[]> = {}
    dados.nos.filter(n => n.tipo === 'OBJETO' || n.tipo === 'ABERTURA').forEach(n => { c[n.chave] = ed.current!.componentes(n.chave) })
    setComps(c)
  }, [dados])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { ed.current?.modoAlcas(modo) }, [modo, dados])
  useEffect(() => { ed.current?.passo(passoMm, passoGraus) }, [passoMm, passoGraus, dados])

  const recarregarCena = async () => {
    const c = await api<any>(`${S}/revisoes/${estado.current.rev}/cena`)
    estado.current = { ...estado.current, versao: c.revisao.versao_cena }
    setDados(c)
  }
  // os comandos saem em fila: cada um parte da versão deixada pelo anterior (cliques rápidos não geram conflito)
  const fila = useRef<Promise<any>>(Promise.resolve())
  function comando(tipo: string, d: any) {
    const vez = fila.current.then(() => enviar(tipo, d))
    fila.current = vez.catch(() => undefined)
    return vez
  }
  async function enviar(tipo: string, d: any) {
    if (!estado.current.editavel) return
    try {
      const r = await api<any>(`${S}/revisoes/${estado.current.rev}/comandos`, { body: { comando_id: novoId(), tipo, dados: d, versao_base: estado.current.versao } })
      estado.current.versao = r.versao
      setErro(''); await recarregarCena()
      return r
    } catch (e: any) { setErro(e.message); await recarregarCena() }
  }
  const desfazerRefazer = (acao: 'desfazer' | 'refazer') => { fila.current = fila.current.then(() => desfazerOuRefazer(acao)).catch(() => undefined) }
  const desfazerOuRefazer = async (acao: 'desfazer' | 'refazer') => {
    try { await api(`${S}/revisoes/${estado.current.rev}/${acao}`, { body: { versao_base: estado.current.versao } }); setErro(''); await recarregarCena() }
    catch (e: any) { setErro(e.message) }
  }

  const nos = dados?.nos ?? []
  const porChave = useMemo(() => new Map(nos.map(n => [n.chave, n])), [nos])
  const filhos = useMemo(() => {
    const m = new Map<string | null, No[]>()
    nos.forEach(n => { const l = m.get(n.pai) ?? []; l.push(n); m.set(n.pai, l) })
    m.forEach(l => l.sort((a, b) => a.ordem - b.ordem))
    return m
  }, [nos])
  const no = sel ? porChave.get(sel.chave) ?? null : null
  const caminho = useMemo(() => {  // ancestrais da seleção ficam abertos na árvore
    const c = new Set<string>()
    let n = no
    while (n) { c.add(n.chave); n = n.pai ? porChave.get(n.pai) ?? null : null }
    if (!sel?.componente && no) c.delete(no.chave)
    return c
  }, [no, sel, porChave])
  const editavel = !!dados?.editavel
  const livre = editavel && !!no && !no.bloqueado

  // onde entra um item novo: no ambiente/grupo selecionado, no ambiente do objeto selecionado ou no 1º ambiente
  const destino = (): No | null => {
    let n: No | null = no
    while (n && n.tipo !== 'AMBIENTE' && n.tipo !== 'GRUPO') n = n.pai ? porChave.get(n.pai) ?? null : null
    return n ?? nos.find(x => x.tipo === 'AMBIENTE') ?? null
  }
  const centro = (amb: No | null) => {
    const c: number[][] = amb?.propriedades?.contorno_mm ?? []
    return c.length ? [c.reduce((s, p) => s + p[0], 0) / c.length, c.reduce((s, p) => s + p[1], 0) / c.length, 0] : [0, 0, 0]
  }

  // teclado: desfazer/refazer, apagar, sair do nível, alternar alças, empurrar no passo
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.closest?.('input,select,textarea')) return
      const k = e.key.toLowerCase()
      if ((e.ctrlKey || e.metaKey) && k === 'z') { e.preventDefault(); desfazerRefazer(e.shiftKey ? 'refazer' : 'desfazer'); return }
      if ((e.ctrlKey || e.metaKey) && k === 'y') { e.preventDefault(); desfazerRefazer('refazer'); return }
      if (k === 'escape') { ed.current?.subirNivel(); return }
      if (k === 'w') setModo('translate')
      if (k === 'e') setModo('rotate')
      if (!sel || !livre) return
      const passo = passoMm || 1
      if (sel.parede != null) {  // setas para cima/baixo empurram a parede para fora/dentro
        if (k === 'arrowup' || k === 'arrowdown') { e.preventDefault(); comando('parede.mover', { chave: sel.chave, parede: sel.parede, deslocamento_mm: k === 'arrowup' ? passo : -passo }) }
        return
      }
      if (no?.tipo === 'ABERTURA' && !sel.componente) {  // abertura: esquerda/direita ao longo da parede, cima/baixo no peitoril
        const pp = no.propriedades, mv: Record<string, [string, number]> = { arrowleft: ['distancia_mm', -passo], arrowright: ['distancia_mm', passo], arrowup: ['peitoril_mm', passo], arrowdown: ['peitoril_mm', -passo] }
        if (mv[k]) { e.preventDefault(); comando('no.propriedades', { chave: no.chave, propriedades: { [mv[k][0]]: (pp[mv[k][0]] ?? 0) + mv[k][1] } }); return }
      }
      if (k === 'delete' && !sel.componente) { comando('no.remover', { chave: sel.chave }); setSel(null); return }
      const d: Record<string, number[]> = { arrowleft: [-passo, 0, 0], arrowright: [passo, 0, 0], arrowup: [0, passo, 0], arrowdown: [0, -passo, 0], pageup: [0, 0, passo], pagedown: [0, 0, -passo] }
      if (d[k]) {
        e.preventDefault()
        const base = sel.componente ? ed.current?.poseComponente(sel.chave, sel.componente)?.posicao_mm : no!.posicao_mm
        if (!base) return
        const p = base.map((v, i) => v + d[k][i])
        if (sel.componente) comando('componente.ajustar', { chave: sel.chave, componente: sel.componente, alteracoes: { posicao_mm: p } })
        else comando('no.transformar', { chave: sel.chave, posicao_mm: p })
      }
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  })

  if (!dados) return erro ? <div className="erro">{erro}</div> : <p className="muted">Carregando o editor…</p>

  const Arvore = ({ n, nivel }: { n: No; nivel: number }) => {
    const aberto = abertos.has(n.chave) || nivel < 3 || caminho.has(n.chave)
    const kids = (filhos.get(n.chave) ?? []).filter(k => k.tipo !== 'ABERTURA'), cs = n.tipo === 'OBJETO' || n.tipo === 'ABERTURA' ? comps[n.chave] ?? [] : []
    const nParedes = n.tipo === 'AMBIENTE' ? (n.propriedades.contorno_mm ?? []).length : 0
    const alternar = () => setAbertos(a => { const b = new Set(a); b.has(n.chave) ? b.delete(n.chave) : b.add(n.chave); return b })
    const ativo = sel?.chave === n.chave && !sel.componente && sel.parede == null
    return <li>
      <div className={`stu-no${ativo ? ' ativo' : ''}${n.visivel ? '' : ' oculto'}`} style={{ paddingLeft: nivel * 14 }}>
        {(kids.length > 0 || cs.length > 0 || nParedes > 0) ? <button className="stu-seta" aria-label={aberto ? 'Recolher' : 'Expandir'} onClick={alternar}>{aberto ? '▾' : '▸'}</button> : <span className="stu-seta" />}
        <button className="stu-nome" onClick={() => ed.current?.selecionar({ chave: n.chave })} title={ROTULO_TIPO[n.tipo]}>{n.nome}</button>
        {n.tipo !== 'IMOVEL' && <>
          <button className="stu-ico" disabled={!editavel} title={n.visivel ? 'Ocultar' : 'Mostrar'} onClick={() => comando('no.visibilidade', { chave: n.chave, visivel: !n.visivel })}>{n.visivel ? '◉' : '○'}</button>
          <button className="stu-ico" disabled={!editavel} title={n.bloqueado ? 'Destravar' : 'Travar'} onClick={() => comando('no.bloquear', { chave: n.chave, bloqueado: !n.bloqueado })}>{n.bloqueado ? '■' : '□'}</button>
        </>}
      </div>
      {aberto && (kids.length > 0 || cs.length > 0 || nParedes > 0) && <ul>
        {cs.map(c => <ArvoreComp key={c.chave} n={n} c={c} nivel={nivel + 1} />)}
        {Array.from({ length: nParedes }, (_, i) => <ArvoreParede key={`parede-${i}`} n={n} i={i} nivel={nivel + 1} />)}
        {kids.map(k => <Arvore key={k.chave} n={k} nivel={nivel + 1} />)}
      </ul>}
    </li>
  }
  const ArvoreParede = ({ n, i, nivel }: { n: No; i: number; nivel: number }) => {
    const c = n.propriedades.contorno_mm, a = c[i], b = c[(i + 1) % c.length]
    const ativo = sel?.chave === n.chave && sel.parede === i
    const vaos = (filhos.get(n.chave) ?? []).filter(x => x.tipo === 'ABERTURA' && x.propriedades.parede === i)
      .sort((x, y) => x.propriedades.distancia_mm - y.propriedades.distancia_mm)
    return <li>
      <div className={`stu-no parede${ativo ? ' ativo' : ''}`} style={{ paddingLeft: nivel * 14 }}>
        <span className="stu-seta" />
        <button className="stu-nome" onClick={() => ed.current?.selecionar({ chave: n.chave, parede: i })}>Parede {i + 1} · {fmt(Math.hypot(b[0] - a[0], b[1] - a[1]), 0)} mm</button>
      </div>
      {vaos.length > 0 && <ul>{vaos.map(v => <Arvore key={v.chave} n={v} nivel={nivel + 1} />)}</ul>}
    </li>
  }
  const ArvoreComp = ({ n, c, nivel }: { n: No; c: Componente; nivel: number }) => {
    const ativo = sel?.chave === n.chave && sel.componente === c.chave, oculto = n.componentes?.[c.chave]?.visivel === false
    return <li>
      <div className={`stu-no comp${ativo ? ' ativo' : ''}${oculto ? ' oculto' : ''}`} style={{ paddingLeft: nivel * 14 }}>
        <span className="stu-seta" />
        <button className="stu-nome" onClick={() => { if (ed.current) { ed.current.dentroDe = n.chave; ed.current.selecionar({ chave: n.chave, componente: c.chave }) } }}>{c.nome}</button>
        <button className="stu-ico" disabled={!editavel || n.bloqueado} title={oculto ? 'Mostrar' : 'Ocultar'}
          onClick={() => comando('componente.ajustar', { chave: n.chave, componente: c.chave, alteracoes: { visivel: oculto ? null : false } })}>{oculto ? '○' : '◉'}</button>
      </div>
      {c.filhos.length > 0 && <ul>{c.filhos.map(f => <ArvoreComp key={f.chave} n={n} c={f} nivel={nivel + 1} />)}</ul>}
    </li>
  }

  const raizes = filhos.get(null) ?? []
  const compSel = sel?.componente ? (() => { const busca = (l: Componente[]): Componente | null => { for (const c of l) { if (c.chave === sel.componente) return c; const f = busca(c.filhos); if (f) return f } return null }; return busca(comps[sel.chave] ?? []) })() : null
  const poseComp = sel?.componente ? ed.current?.poseComponente(sel.chave, sel.componente) : null

  return <div className="stu-editor">
    <div className="stu-barra">
      <Link to={`/studio/projetos/${id}`} className="muted">‹ {projeto?.codigo} · {projeto?.nome}</Link>
      <span className="muted">{editavel ? `versão ${dados.revisao.versao_cena}` : 'somente leitura'}</span>
      <div className="botoes">
        <button disabled={!editavel} onClick={() => desfazerRefazer('desfazer')} title="Ctrl+Z">Desfazer</button>
        <button disabled={!editavel} onClick={() => desfazerRefazer('refazer')} title="Ctrl+Shift+Z">Refazer</button>
        <button className={modo === 'translate' ? 'primario' : ''} onClick={() => setModo('translate')} title="W">Mover</button>
        <button className={modo === 'rotate' ? 'primario' : ''} onClick={() => setModo('rotate')} title="E">Girar</button>
        <label className="stu-passo">Passo<select value={passoMm} onChange={e => setPassoMm(+e.target.value)}>{PASSOS_MM.map(p => <option key={p} value={p}>{p ? `${p} mm` : 'livre'}</option>)}</select></label>
        <label className="stu-passo">Giro<select value={passoGraus} onChange={e => setPassoGraus(+e.target.value)}>{PASSOS_GRAUS.map(p => <option key={p} value={p}>{p ? `${fmt(p)}°` : 'livre'}</option>)}</select></label>
        <button disabled={!editavel} onClick={() => setModal('ambiente')}>Novo ambiente</button>
        <button disabled={!editavel || !nos.some(n => n.tipo === 'AMBIENTE')} onClick={() => setModal('objeto')}>Inserir objeto</button>
        <button disabled={!editavel || !destino()} onClick={() => { const d = destino(); if (d) comando('no.criar', { tipo: 'GRUPO', pai: d.chave, nome: 'Grupo' }) }}>Novo grupo</button>
        <button disabled={!editavel} onClick={() => setModal('importar')}>Trazer ambiente 3D</button>
        <label className="stu-passo"><input type="checkbox" checked={cortar} onChange={e => { setCortar(e.target.checked); if (ed.current) ed.current.cortar = e.target.checked }} /> Cortar paredes</label>
        <button className={planta ? 'primario' : ''} onClick={() => { const v = !planta; setPlanta(v); ed.current?.vista(v) }} title="Vista de cima com as medidas">{planta ? 'Voltar ao 3D' : 'Planta 2D'}</button>
        <button onClick={() => planta ? ed.current?.vista(true) : ed.current?.enquadrar()}>Enquadrar</button>
        <button onClick={() => { const a = document.createElement('a'); a.href = ed.current!.imagem(); a.download = `${projeto?.codigo ?? 'cena'}.jpg`; a.click() }}>Salvar imagem</button>
        <button disabled={!editavel} onClick={() => setModal('versao')}>Salvar versão</button>
      </div>
    </div>
    {erro && <div className="erro">{erro}</div>}
    <div className="stu-corpo">
      <aside className="stu-arvore"><ul>{raizes.map(n => <Arvore key={n.chave} n={n} nivel={0} />)}</ul>
        <p className="muted">Clique para selecionar (paredes também); duplo clique na cena entra no objeto ou na porta (folhas, gavetas, puxadores…); Esc sobe um nível.</p></aside>
      <div ref={host} className="stu-palco" />
      <aside className="stu-props">
        {!no && <p className="muted">Selecione algo na cena ou na árvore. Setas movem no passo escolhido (Page Up/Down sobe e desce); W move, E gira.</p>}
        {no && sel?.parede != null && (() => {
          const c: number[][] = no.propriedades.contorno_mm, i = sel.parede, k = c.length, a = c[i], b = c[(i + 1) % k]
          const L = Math.hypot(b[0] - a[0], b[1] - a[1]), cfg = (no.propriedades.paredes ?? [])[i] ?? {}
          const H = cfg.altura_mm ?? no.propriedades.pe_direito_mm ?? 2700, E = cfg.espessura_mm ?? 120
          const inserir = (t: string) => {
            const dim = DIM_ABERTURA[t], qtd = nos.filter(x => x.tipo === 'ABERTURA' && x.pai === no.chave && x.propriedades.tipo_abertura === t).length
            comando('no.criar', { tipo: 'ABERTURA', pai: no.chave, nome: `${ROTULO_ABERTURA[t]} ${qtd + 1}`, dimensoes_mm: dim,
              propriedades: { tipo_abertura: t, parede: i, distancia_mm: Math.max(0, arred((L - dim[0]) / 2)) } })
          }
          return <>
            <h3>Parede {i + 1}{no.bloqueado && ' (travado)'}</h3>
            <p className="muted">Do ambiente {no.nome}. Arraste a alça azul para mover a parede (as vizinhas esticam) e a verde para mudar a altura.</p>
            <div className="stu-trio">
              <Numero rotulo="Comprimento" unidade="mm" passo={passoMm || 1} valor={L} desabilitado={!livre}
                aoMudar={v => { if (v > 0) comando('parede.vertice', { chave: no.chave, vertice: (i + 1) % k, posicao_mm: [arred(a[0] + (b[0] - a[0]) * v / L), arred(a[1] + (b[1] - a[1]) * v / L)] }) }} />
              <Numero rotulo="Altura" unidade="mm" passo={passoMm || 1} valor={H} desabilitado={!livre} aoMudar={v => comando('parede.ajustar', { chave: no.chave, parede: i, altura_mm: v })} />
              <Numero rotulo="Espessura" unidade="mm" passo={passoMm || 1} valor={E} desabilitado={!livre} aoMudar={v => comando('parede.ajustar', { chave: no.chave, parede: i, espessura_mm: v })} />
            </div>
            <Numero key={`desl-${dados.revisao.versao_cena}`} rotulo="Deslocar (+ para fora, − para dentro)" unidade="mm" passo={passoMm || 1} valor={0} desabilitado={!livre}
              aoMudar={v => { if (v) comando('parede.mover', { chave: no.chave, parede: i, deslocamento_mm: v }) }} />
            <label className="stu-cor">Cor da parede<input type="color" disabled={!livre} value={cfg.cor ?? no.materiais.paredes?.cor ?? '#EEE9E0'}
              onChange={e => comando('parede.ajustar', { chave: no.chave, parede: i, cor: e.target.value })} /></label>
            {livre && <>
              <h4>Inserir nesta parede</h4>
              <div className="botoes">{Object.keys(DIM_ABERTURA).map(t => <button key={t} className="pequeno" onClick={() => inserir(t)}>{ROTULO_ABERTURA[t]}</button>)}</div>
              <div className="botoes">
                <button className="pequeno" onClick={() => comando('parede.dividir', { chave: no.chave, parede: i, distancia_mm: arred(L / 2) })}>Dividir no meio</button>
                {k > 3 && <button className="pequeno" onClick={() => { comando('parede.unir', { chave: no.chave, vertice: (i + 1) % k }); ed.current?.selecionar({ chave: no.chave }) }}>Unir com a próxima</button>}
                <button className="pequeno" disabled={!Object.keys(cfg).length} onClick={() => comando('parede.ajustar', { chave: no.chave, parede: i, altura_mm: null, espessura_mm: null, cor: null })}>Voltar ao padrão</button>
              </div>
            </>}
          </>
        })()}
        {no && !sel?.componente && sel?.parede == null && <>
          <h3>{ROTULO_TIPO[no.tipo]}{no.bloqueado && ' (travado)'}</h3>
          <label>Nome<input defaultValue={no.nome} key={no.chave + no.nome} disabled={!editavel} maxLength={120}
            onBlur={e => { const v = e.target.value.trim(); if (v && v !== no.nome) comando('no.renomear', { chave: no.chave, nome: v }) }} /></label>
          {no.tipo === 'ABERTURA' && (() => {
            const pp = no.propriedades, dim = no.dimensoes_mm ?? DIM_ABERTURA[pp.tipo_abertura]
            const prop = (campo: string, v: any) => comando('no.propriedades', { chave: no.chave, propriedades: { [campo]: v } })
            return <>
              <label>Tipo<select value={pp.tipo_abertura} disabled={!livre} onChange={e => prop('tipo_abertura', e.target.value)}>
                {Object.entries(ROTULO_ABERTURA).map(([k, r]) => <option key={k} value={k}>{r}</option>)}</select></label>
              <p className="muted">Na parede {pp.parede + 1}. Arraste a alça para correr ao longo da parede.</p>
              <div className="stu-trio">
                <Numero rotulo="Largura" unidade="mm" passo={passoMm || 1} valor={dim[0]} desabilitado={!livre} aoMudar={v => { if (v > 0) comando('no.dimensionar', { chave: no.chave, dimensoes_mm: [v, dim[1], dim[2]] }) }} />
                <Numero rotulo="Altura" unidade="mm" passo={passoMm || 1} valor={dim[2]} desabilitado={!livre} aoMudar={v => { if (v > 0) comando('no.dimensionar', { chave: no.chave, dimensoes_mm: [dim[0], dim[1], v] }) }} />
                <Numero rotulo="Peitoril" unidade="mm" passo={passoMm || 1} valor={pp.peitoril_mm ?? 0} desabilitado={!livre} aoMudar={v => prop('peitoril_mm', v)} />
              </div>
              <Numero rotulo="Distância do início da parede" unidade="mm" passo={passoMm || 1} valor={pp.distancia_mm ?? 0} desabilitado={!livre} aoMudar={v => prop('distancia_mm', v)} />
              {pp.tipo_abertura === 'PORTA' && <div className="stu-trio">
                <label>Dobradiça<select value={pp.lado ?? 'ESQUERDA'} disabled={!livre} onChange={e => prop('lado', e.target.value)}><option value="ESQUERDA">Esquerda</option><option value="DIREITA">Direita</option></select></label>
                <label>Folhas<select value={pp.folhas ?? 1} disabled={!livre} onChange={e => prop('folhas', +e.target.value)}><option value={1}>1</option><option value={2}>2</option></select></label>
              </div>}
              {pp.tipo_abertura !== 'PASSAGEM' && livre && <>
                <h4>Abrir</h4>
                <div className="botoes">{([[0, 'Fechada'], [0.5, 'Meio aberta'], [1, 'Aberta']] as const).map(([f, r]) =>
                  <button key={r} className="pequeno" onClick={() => (ed.current?.abrirAbertura(no.chave, f) ?? []).forEach(x => comando('componente.ajustar', { chave: no.chave, componente: x.componente, alteracoes: x.alteracoes }))}>{r}</button>)}</div>
              </>}
            </>
          })()}
          {no.tipo !== 'IMOVEL' && no.tipo !== 'ABERTURA' && <>
            <h4>Posição</h4>
            <div className="stu-trio">{['X', 'Y', 'Z'].map((eixo, i) => <Numero key={eixo} rotulo={eixo} unidade="mm" passo={passoMm} valor={no.posicao_mm[i]} desabilitado={!livre}
              aoMudar={v => { const p = [...no.posicao_mm]; p[i] = v; comando('no.transformar', { chave: no.chave, posicao_mm: p }) }} />)}</div>
            <h4>Giro</h4>
            <div className="stu-trio">{['X', 'Y', 'Z'].map((eixo, i) => <Numero key={eixo} rotulo={eixo} unidade="°" passo={passoGraus} valor={grausDeQ(no.rotacao_q)[i]} desabilitado={!livre}
              aoMudar={v => { const g = grausDeQ(no.rotacao_q); g[i] = v; comando('no.transformar', { chave: no.chave, rotacao_q: qDeGraus(g) }) }} />)}</div>
          </>}
          {no.tipo === 'OBJETO' && no.dimensoes_mm && <>
            <h4>Dimensões</h4>
            <div className="stu-trio">{['Largura', 'Profund.', 'Altura'].map((r, i) => <Numero key={r} rotulo={r} unidade="mm" passo={passoMm || 1} valor={no.dimensoes_mm![i]} desabilitado={!livre}
              aoMudar={v => { if (v <= 0) return; const d = [...no.dimensoes_mm!]; d[i] = v; comando('no.dimensionar', { chave: no.chave, dimensoes_mm: d }) }} />)}</div>
          </>}
          {no.tipo === 'AMBIENTE' && <>
            <h4>Ambiente</h4>
            <Numero rotulo="Pé-direito" unidade="mm" passo={10} valor={no.propriedades.pe_direito_mm ?? 2700} desabilitado={!livre}
              aoMudar={v => comando('no.propriedades', { chave: no.chave, propriedades: { pe_direito_mm: v } })} />
            {(['piso', 'paredes'] as const).map(slot => <label key={slot} className="stu-cor">{slot === 'piso' ? 'Cor do piso' : 'Cor das paredes'}
              <input type="color" disabled={!livre} value={no.materiais[slot]?.cor ?? (slot === 'piso' ? '#C9A97F' : '#EEE9E0')}
                onChange={e => comando('no.material', { chave: no.chave, slot, material: { cor: e.target.value } })} /></label>)}
          </>}
          {no.tipo === 'OBJETO' && <>
            <h4>Materiais</h4>
            {[...new Set((comps[no.chave] ?? []).flatMap(function todos(c): string[] { return [...c.slots, ...c.filhos.flatMap(todos)] }))].map(slot =>
              <label key={slot} className="stu-cor">{ROTULO_SLOT[slot] ?? slot}<input type="color" disabled={!livre} value={no.materiais[slot]?.cor ?? PADRAO[slot] ?? '#B9A68C'}
                onChange={e => comando('no.material', { chave: no.chave, slot, material: { cor: e.target.value } })} /></label>)}
            <p className="muted">Duplo clique no objeto (ou clique numa parte na árvore) para mexer em cada componente.</p>
          </>}
          {editavel && no.tipo !== 'IMOVEL' && no.tipo !== 'PAVIMENTO' && <div className="botoes">
            <button className="pequeno" disabled={no.bloqueado} onClick={() => comando('no.duplicar', { chave: no.chave, deslocamento_mm: [500, 0, 0] })}>Duplicar</button>
            <button className="pequeno perigo" disabled={no.bloqueado} onClick={() => { comando('no.remover', { chave: no.chave }); setSel(null) }}>Remover</button>
          </div>}
        </>}
        {no && sel?.componente && <>
          <h3>{compSel?.nome ?? sel.componente}</h3>
          <p className="muted">Componente de {no.nome}. As mudanças valem só para este objeto.</p>
          {poseComp && <>
            <h4>Posição (no objeto)</h4>
            <div className="stu-trio">{['X', 'Y', 'Z'].map((eixo, i) => <Numero key={eixo} rotulo={eixo} unidade="mm" passo={passoMm} valor={poseComp.posicao_mm[i]} desabilitado={!livre}
              aoMudar={v => { const p = [...poseComp.posicao_mm]; p[i] = v; comando('componente.ajustar', { chave: no.chave, componente: sel.componente, alteracoes: { posicao_mm: p } }) }} />)}</div>
            <h4>Giro</h4>
            <div className="stu-trio">{['X', 'Y', 'Z'].map((eixo, i) => <Numero key={eixo} rotulo={eixo} unidade="°" passo={passoGraus} valor={grausDeQ(poseComp.rotacao_q)[i]} desabilitado={!livre}
              aoMudar={v => { const g = grausDeQ(poseComp.rotacao_q); g[i] = v; comando('componente.ajustar', { chave: no.chave, componente: sel.componente, alteracoes: { rotacao_q: qDeGraus(g) } }) }} />)}</div>
          </>}
          {(compSel?.slots ?? []).length > 0 && <h4>Material desta parte</h4>}
          {(compSel?.slots ?? []).map(slot => <label key={slot} className="stu-cor">{ROTULO_SLOT[slot] ?? slot}
            <input type="color" disabled={!livre} value={no.componentes?.[sel.componente!]?.materiais?.[slot]?.cor ?? no.materiais[slot]?.cor ?? PADRAO[slot] ?? '#B9A68C'}
              onChange={e => comando('componente.ajustar', { chave: no.chave, componente: sel.componente, alteracoes: { materiais: { ...(no.componentes?.[sel.componente!]?.materiais ?? {}), [slot]: { cor: e.target.value } } } })} /></label>)}
          {editavel && <div className="botoes">
            <button className="pequeno" disabled={!livre || !no.componentes?.[sel.componente]} onClick={() => comando('componente.ajustar', { chave: no.chave, componente: sel.componente, alteracoes: null })}>Voltar ao padrão</button>
            <button className="pequeno" onClick={() => ed.current?.subirNivel()}>Subir um nível (Esc)</button>
          </div>}
        </>}
      </aside>
    </div>

    {modal === 'ambiente' && <NovoAmbiente aoFechar={() => setModal(null)} aoCriar={d => {
      setModal(null)
      const pav = nos.find(n => n.tipo === 'PAVIMENTO')
      if (pav) comando('no.criar', { tipo: 'AMBIENTE', pai: pav.chave, nome: d.nome, posicao_mm: [d.x, 0, 0],
        propriedades: { contorno_mm: [[0, 0], [d.largura, 0], [d.largura, d.profundidade], [0, d.profundidade]], pe_direito_mm: d.pe_direito } })
    }} proximoX={Math.max(0, ...nos.filter(n => n.tipo === 'AMBIENTE').map(n => n.posicao_mm[0] + Math.max(...(n.propriedades.contorno_mm ?? [[0, 0]]).map((p: number[]) => p[0])) + 500))} />}
    {modal === 'objeto' && <InserirObjeto aoFechar={() => setModal(null)} aoEscolher={o => {
      setModal(null)
      const d = destino()
      if (d) comando('no.criar', { tipo: 'OBJETO', pai: d.chave, nome: o.nome, modelo: o.modelo, produto_id: o.produto_id ?? null, posicao_mm: d.tipo === 'AMBIENTE' ? centro(d) : [0, 0, 0], dimensoes_mm: o.dimensoes_mm })
    }} />}
    {modal === 'importar' && <TrazerAmbiente aoFechar={() => setModal(null)} aoEscolher={async aid => {
      setModal(null)
      const pav = nos.find(n => n.tipo === 'PAVIMENTO')
      if (!pav) return
      try { await api(`${S}/revisoes/${estado.current.rev}/importar-ambiente`, { body: { ambiente_id: aid, pai: pav.chave, versao_base: estado.current.versao, comando_id: novoId() } }); await recarregarCena(); ed.current?.enquadrar() }
      catch (e: any) { setErro(e.message) }
    }} />}
    {modal === 'versao' && <NomeVersao aoFechar={() => setModal(null)} aoSalvar={async nome => {
      setModal(null)
      try { await api(`${S}/revisoes/${estado.current.rev}/salvar-versao`, { body: { nome } }); await carregar() } catch (e: any) { setErro(e.message) }
    }} />}
  </div>
}

function NovoAmbiente({ aoFechar, aoCriar, proximoX }: { aoFechar: () => void; aoCriar: (d: any) => void; proximoX: number }) {
  const [d, setD] = useState({ nome: '', largura: '4000', profundidade: '3000', pe_direito: '2700' })
  const ok = d.nome.trim().length >= 1 && num(d.largura) >= 500 && num(d.profundidade) >= 500 && num(d.pe_direito) >= 2000 && num(d.pe_direito) <= 8000
  return <Modal titulo="Novo ambiente" onFechar={aoFechar} estreito>
    <p className="muted">Começa retangular; medidas em milímetros.</p>
    <div className="form">
      <label className="span4">Nome<input value={d.nome} onChange={e => setD({ ...d, nome: e.target.value })} placeholder="Ex.: Cozinha" autoFocus /></label>
      <label className="span1">Largura (mm)<input inputMode="decimal" value={d.largura} onChange={e => setD({ ...d, largura: e.target.value })} /></label>
      <label className="span1">Profundidade (mm)<input inputMode="decimal" value={d.profundidade} onChange={e => setD({ ...d, profundidade: e.target.value })} /></label>
      <label className="span2">Pé-direito (mm)<input inputMode="decimal" value={d.pe_direito} onChange={e => setD({ ...d, pe_direito: e.target.value })} /></label>
    </div>
    <div className="botoes"><button onClick={aoFechar}>Cancelar</button>
      <button className="primario" disabled={!ok} onClick={() => aoCriar({ nome: d.nome.trim(), largura: num(d.largura), profundidade: num(d.profundidade), pe_direito: num(d.pe_direito), x: proximoX })}>Criar</button></div>
  </Modal>
}

const GENERICOS: [string, string, number[]][] = [
  ['SOFA', 'Sofá', [2200, 950, 820]], ['POLTRONA', 'Poltrona', [800, 820, 900]], ['MESA', 'Mesa', [1600, 900, 750]],
  ['CADEIRA', 'Cadeira', [480, 520, 850]], ['ARMARIO', 'Armário', [1200, 550, 2100]], ['APARADOR', 'Aparador', [1600, 420, 780]],
  ['CAMA', 'Cama', [1580, 1980, 1000]], ['TAPETE', 'Tapete', [2500, 2000, 12]], ['LUMINARIA', 'Luminária de piso', [400, 400, 1650]],
  ['GELADEIRA', 'Geladeira', [900, 700, 1800]], ['PESSOA', 'Pessoa (escala)', [500, 300, 1750]], ['CAIXA', 'Caixa', [500, 500, 500]],
]

function InserirObjeto({ aoFechar, aoEscolher }: { aoFechar: () => void; aoEscolher: (o: any) => void }) {
  const [catalogo, setCatalogo] = useState<any[]>([])
  useEffect(() => { api<any[]>('/ambientes3d/produtos').then(setCatalogo).catch(() => setCatalogo([])) }, [])
  return <Modal titulo="Inserir objeto" onFechar={aoFechar}>
    <h4>Modelos com componentes</h4>
    <div className="stu-cards">{GENERICOS.map(([k, nome, dim]) => <button key={k} className="card" onClick={() => aoEscolher({ nome, modelo: `generico:${k}`, dimensoes_mm: dim })}>
      <b>{NOMES_MODELOS[k] ?? nome}</b><span className="muted">{dim.map(v => fmt(v, 0)).join(' × ')} mm</span></button>)}</div>
    <h4>Produtos do catálogo</h4>
    <div className="stu-cards">{catalogo.map(p => <button key={p.produto_id} className="card" onClick={() => aoEscolher({ nome: p.nome, produto_id: p.produto_id,
      modelo: p.modelo ? `produto:${p.produto_id}` : `generico:${p.forma}`, dimensoes_mm: [p.largura, p.profundidade, p.altura].map((v: number) => Math.round(v * 1000)) })}>
      <b>{p.nome}</b><span className="muted">{[p.largura, p.profundidade, p.altura].map((v: number) => fmt(v * 1000, 0)).join(' × ')} mm{p.modelo ? ' · modelo 3D real' : ''}</span></button>)}
      {!catalogo.length && <p className="muted">Nenhum produto com ficha 3D.</p>}</div>
    <div className="botoes"><button onClick={aoFechar}>Fechar</button></div>
  </Modal>
}

function TrazerAmbiente({ aoFechar, aoEscolher }: { aoFechar: () => void; aoEscolher: (id: number) => void }) {
  const [lista, setLista] = useState<any[] | null>(null)
  useEffect(() => { api<any[]>(`${S}/ambientes-3d`).then(setLista).catch(() => setLista([])) }, [])
  return <Modal titulo="Trazer ambiente do Ambientes 3D" onFechar={aoFechar} estreito>
    <p className="muted">Faz uma cópia em milímetros: planta, pé-direito, materiais e móveis. O original não muda.</p>
    {lista === null ? <p className="muted">Carregando…</p> : <div className="tabela"><table><tbody>
      {lista.map(a => <tr key={a.id}><td>{a.nome}{a.ficticio && <span className="muted"> · fictício</span>}</td><td><button className="pequeno" onClick={() => aoEscolher(a.id)}>Trazer</button></td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum ambiente.</div>}</div>}
    <div className="botoes"><button onClick={aoFechar}>Fechar</button></div>
  </Modal>
}

function NomeVersao({ aoFechar, aoSalvar }: { aoFechar: () => void; aoSalvar: (nome: string) => void }) {
  const [t, setT] = useState('')
  return <Modal titulo="Salvar versão" onFechar={aoFechar} estreito>
    <p className="muted">A versão fica congelada; você continua editando uma cópia. Dá para voltar a ela quando quiser.</p>
    <div className="form"><label className="span4">Nome da versão<input value={t} maxLength={120} onChange={e => setT(e.target.value)} placeholder="Ex.: Primeira proposta ao cliente" autoFocus /></label></div>
    <div className="botoes"><button onClick={aoFechar}>Cancelar</button><button className="primario" disabled={t.trim().length < 3} onClick={() => aoSalvar(t.trim())}>Salvar</button></div>
  </Modal>
}
