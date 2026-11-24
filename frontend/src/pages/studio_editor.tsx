// claude-2 — Studio: editor da cena, pensado para o arquiteto (pedido do usuário: fácil, sem preencher eixos).
// Arrastar o objeto move pelo chão e encosta na parede; o anel em volta gira (15 em 15°); a barrinha sobre o objeto
// gira 90°, encosta na parede, duplica, abre as peças, trava e exclui. O painel mostra só o essencial (medidas, giro,
// altura do chão, acabamentos em amostras, movimentos, encaixe, luz); a posição exata fica em "Ajuste fino".
// Tela cheia: só navegação, sem edição. Cada ação é um comando com versão; desfazer/refazer exatos.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, getColigada, getFilial, getToken } from '../api'
import Modal from '../components/Modal'
import {
  EditorCena, PADRAO, ROTULO_SLOT, acabamentosDoSlot, giroZ, grausDeQ, qDeGraus, qGiroZ,
  type Acabamento, type Componente, type No, type Selecao,
} from './studio_cena'

const S = '/studio'
const novoId = () => (crypto.randomUUID?.() ?? `${Date.now()}${Math.random()}`).replace(/[^a-z0-9]/gi, '')
const fmt = (n: number, d = 1) => (Math.round(n * 10 ** d) / 10 ** d).toLocaleString('pt-BR', { maximumFractionDigits: d })
const num = (s: string) => Number(String(s).replace(/\./g, '').replace(',', '.'))
const arred = (v: number) => Math.round(v * 10) / 10
const ROTULO_TIPO: Record<string, string> = { IMOVEL: 'Imóvel', PAVIMENTO: 'Pavimento', AMBIENTE: 'Ambiente', GRUPO: 'Grupo', OBJETO: 'Objeto', ABERTURA: 'Abertura' }
const ROTULO_ABERTURA: Record<string, string> = { PORTA: 'Porta', JANELA: 'Janela', PASSAGEM: 'Passagem' }
const DIM_ABERTURA: Record<string, number[]> = { PORTA: [800, 40, 2100], JANELA: [1200, 40, 1200], PASSAGEM: [900, 40, 2100] }
const PASSOS_MM = [1, 5, 10, 50, 100]
const KELVINS: [number, string][] = [[2200, 'Âmbar'], [2700, 'Quente'], [3000, 'Quente suave'], [4000, 'Neutra'], [5000, 'Fria'], [6500, 'Muito fria']]
const ROTULO_VAR: Record<string, string> = {
  tipo: 'Tipo', formato: 'Formato', cobertura: 'Cobertura', especie: 'Espécie', estilo: 'Estilo', acabamento: 'Acabamento', montagem: 'Instalação',
  garfo: 'Garfo', faca: 'Faca', colher: 'Colher', cilindrico: 'Cilíndrico', conico: 'Cônico', bojudo: 'Bojudo', terra: 'Terra', pedriscos: 'Pedriscos', musgo: 'Musgo',
  minimalista: 'Minimalista', classica: 'Clássica', contemporanea: 'Contemporânea', luxo: 'Luxo', basica: 'Básica', 'branco-brilhante': 'Branco brilhante',
  'branco-fosco': 'Branco fosco', pedra: 'Pedra', cobre: 'Cobre', acrilico: 'Acrílico', 'solid-surface': 'Solid surface', PISO: 'De piso', PAREDE: 'De parede',
  BORDA: 'De borda', cromado: 'Cromado', 'inox-escovado': 'Inox escovado', 'preto-fosco': 'Preto fosco', dourado: 'Dourado', bronze: 'Bronze',
}
const rotuloVar = (v: string, nomes?: Record<string, string>) => nomes?.[v] ?? ROTULO_VAR[v] ?? v

// modelos genéricos por família (o catálogo versionado complementa)
const FAMILIAS: [string, [string, string, number[]][]][] = [
  ['Cozinha', [['GELADEIRA', 'Geladeira', [900, 700, 1800]], ['BALCAO', 'Balcão com gavetas', [800, 560, 900]], ['ARMARIO', 'Armário', [1200, 550, 2100]],
    ['DIVISOR_TALHERES', 'Divisor de talheres', [300, 420, 50]], ['TALHER', 'Talher', [25, 200, 15]], ['GARRAFA', 'Garrafa', [75, 75, 300]], ['CAIXA_LEITE', 'Caixa de leite', [95, 63, 195]]]],
  ['Sala e quarto', [['SOFA', 'Sofá', [2200, 950, 820]], ['POLTRONA', 'Poltrona', [800, 820, 900]], ['MESA', 'Mesa', [1600, 900, 750]], ['CADEIRA', 'Cadeira', [480, 520, 850]],
    ['APARADOR', 'Aparador', [1600, 420, 780]], ['CAMA', 'Cama', [1580, 1980, 1000]], ['TAPETE', 'Tapete', [2500, 2000, 12]], ['CORTINA', 'Cortina', [2000, 120, 2600]]]],
  ['Banheiro', [['BANHEIRA', 'Banheira', [1700, 750, 580]], ['TORNEIRA', 'Torneira', [60, 250, 1000]]]],
  ['Plantas', [['VASO', 'Vaso', [400, 400, 450]], ['PLANTA', 'Planta', [700, 700, 1400]]]],
  ['Iluminação', [['LUMINARIA', 'Luminária de piso', [400, 400, 1650]], ['PENDENTE', 'Pendente', [400, 400, 500]], ['SPOT', 'Spot de embutir', [90, 90, 60]]]],
  ['Escala e outros', [['PESSOA', 'Pessoa (escala)', [500, 300, 1750]], ['CAIXA', 'Caixa', [500, 500, 500]]]],
]

async function baixarArquivoCatalogo(versaoId: number) {
  const h: Record<string, string> = { Authorization: `Bearer ${getToken()}` }
  const col = getColigada(), fil = getFilial()
  if (col) h['X-Coligada-Id'] = col
  if (fil) h['X-Filial-Id'] = fil
  const r = await fetch(`/api${S}/catalogo/versoes/${versaoId}/arquivo`, { headers: h })
  if (!r.ok) throw new Error('Modelo do catálogo indisponível')
  return r.arrayBuffer()
}

async function baixarModelo(produtoId: number) {
  const h: Record<string, string> = { Authorization: `Bearer ${getToken()}` }
  const col = getColigada(), fil = getFilial()
  if (col) h['X-Coligada-Id'] = col
  if (fil) h['X-Filial-Id'] = fil
  const r = await fetch(`/api/ambientes3d/produtos/${produtoId}/modelo.glb`, { headers: h })
  if (!r.ok) throw new Error('Modelo 3D indisponível')
  return r.arrayBuffer()
}

/** Campo numérico que só grava ao confirmar (Enter ou sair do campo). */
function Numero({ valor, rotulo, unidade, passo, desabilitado, aoMudar }: { valor: number; rotulo: string; unidade: string; passo?: number; desabilitado?: boolean; aoMudar: (v: number) => void }) {
  const [t, setT] = useState(fmt(valor, 1))
  useEffect(() => { setT(fmt(valor, 1)) }, [valor])
  const confirmar = () => { const v = num(t); if (Number.isFinite(v) && Math.abs(v - valor) > 1e-9) aoMudar(v); else setT(fmt(valor, 1)) }
  return <label className="stu-num">{rotulo}<span><input inputMode="decimal" value={t} disabled={desabilitado} onChange={e => setT(e.target.value)}
    onBlur={confirmar} onKeyDown={e => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur()
      if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); const v = num(t) + (e.key === 'ArrowUp' ? 1 : -1) * (passo || 1); setT(fmt(v, 1)); aoMudar(v) } }} />
    <small>{unidade}</small></span></label>
}

/** Amostras de acabamento; "+" abre o seletor de outra cor. */
function Amostras({ slot, atual, desabilitado, aoEscolher }: { slot: string; atual?: string; desabilitado?: boolean; aoEscolher: (a: Partial<Acabamento>) => void }) {
  const lista = acabamentosDoSlot(slot)
  return <div className="stu-amostras" role="group" aria-label={ROTULO_SLOT[slot] ?? slot}>
    {lista.map(a => <button key={a.nome} type="button" className={`stu-amostra${atual?.toLowerCase() === a.cor.toLowerCase() ? ' ativa' : ''}`} disabled={desabilitado}
      title={a.nome} aria-label={a.nome} style={{ background: a.cor }} onClick={() => aoEscolher(a)} />)}
    <label className="stu-amostra outra" title="Outra cor"><input type="color" disabled={desabilitado} value={atual ?? PADRAO[slot] ?? '#B9A68C'} onChange={e => aoEscolher({ cor: e.target.value })} />+</label>
  </div>
}

/** Controle de uma articulação (porta, gaveta, prateleira, cortina, água): desliza e grava ao soltar. */
function Movimento({ rotulo, j, valor, desabilitado, aoMudar }: { rotulo: string; j: any; valor: number; desabilitado?: boolean; aoMudar: (v: number) => void }) {
  const [v, setV] = useState(valor)
  useEffect(() => { setV(valor) }, [valor])
  const un = j.unidade === 'graus' ? '°' : j.unidade === '%' ? '%' : 'mm'
  const confirmar = () => { if (Math.abs(v - valor) > 1e-9) aoMudar(v) }
  return <label className="stu-mov">{rotulo}<span>
    <input type="range" min={j.min} max={j.max} step={j.passo ?? (j.unidade === 'mm' ? 5 : 1)} value={v} disabled={desabilitado}
      onChange={e => setV(+e.target.value)} onPointerUp={confirmar} onKeyUp={confirmar} onBlur={confirmar} />
    <small>{fmt(v, 0)} {un}</small></span></label>
}

export default function EditorStudio() {
  const { id } = useParams()
  const [projeto, setProjeto] = useState<any>(null)
  const [dados, setDados] = useState<{ revisao: any; nos: No[]; editavel: boolean } | null>(null)
  const [sel, setSel] = useState<Selecao>(null)
  const [erro, setErro] = useState('')
  const [avisos, setAvisos] = useState<string[]>([])
  const [passoMm, setPassoMm] = useState(10)
  const [abertos, setAbertos] = useState<Set<string>>(new Set())
  const [modal, setModal] = useState<null | 'ambiente' | 'objeto' | 'importar' | 'versao' | 'render' | { remover: No }>(null)
  const [comps, setComps] = useState<Record<string, Componente[]>>({})
  const [cortar, setCortar] = useState(true)
  const [planta, setPlanta] = useState(false)
  const [mais, setMais] = useState(false)
  const [telaCheia, setTelaCheia] = useState(false)
  const [arvoreAberta, setArvoreAberta] = useState(true)
  const host = useRef<HTMLDivElement>(null)
  const palco = useRef<HTMLDivElement>(null)
  const barra = useRef<HTMLDivElement>(null)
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
  // sem conexão: a alteração fica guardada neste navegador (com o mesmo código, o reenvio não duplica) e vai
  // quando a conexão voltar; se o projeto mudou nesse meio-tempo, ela é descartada com aviso (T29)
  const chavePend = () => `stu-pendentes-${estado.current.rev}`
  const lerPend = (): any[] => { try { return JSON.parse(localStorage.getItem(chavePend()) ?? '[]') } catch { return [] } }
  const gravarPend = (l: any[]) => { try { if (l.length) localStorage.setItem(chavePend(), JSON.stringify(l)); else localStorage.removeItem(chavePend()) } catch { /* sem armazenamento */ } }
  const [pendentes, setPendentes] = useState(0)
  const semRede = (e: any) => e instanceof TypeError || /fetch|network|conex|timeout/i.test(String(e?.message ?? ''))
  async function enviar(tipo: string, d: any, cid = novoId()) {
    if (!estado.current.editavel) return
    if (lerPend().length) { const l = [...lerPend(), { tipo, dados: d, comando_id: cid }]; gravarPend(l); setPendentes(l.length); return }
    try {
      const r = await api<any>(`${S}/revisoes/${estado.current.rev}/comandos`, { body: { comando_id: cid, tipo, dados: d, versao_base: estado.current.versao } })
      estado.current.versao = r.versao
      setErro(''); if (r.avisos?.length) setAvisos(r.avisos)
      await recarregarCena()
      return r
    } catch (e: any) {
      if (semRede(e)) { const l = [...lerPend(), { tipo, dados: d, comando_id: cid }]; gravarPend(l); setPendentes(l.length); return }
      setErro(e.message); await recarregarCena()
    }
  }
  const reenviar = async () => {
    let l = lerPend()
    while (l.length) {
      const c = l[0]
      try {
        const r = await api<any>(`${S}/revisoes/${estado.current.rev}/comandos`, { body: { comando_id: c.comando_id, tipo: c.tipo, dados: c.dados, versao_base: estado.current.versao } })
        estado.current.versao = r.versao
      } catch (e: any) {
        if (semRede(e)) break
        setErro(`Alterações feitas sem conexão foram descartadas: ${e.message}`)
        l = []
        break
      }
      l = l.slice(1)
    }
    gravarPend(l); setPendentes(l.length)
    if (!l.length) await recarregarCena().catch(() => undefined)
  }
  useEffect(() => {
    if (!dados) return
    setPendentes(lerPend().length)
    const t = setInterval(() => { if (lerPend().length) fila.current = fila.current.then(reenviar).catch(() => undefined) }, 10000)
    const on = () => { fila.current = fila.current.then(reenviar).catch(() => undefined) }
    window.addEventListener('online', on)
    return () => { clearInterval(t); window.removeEventListener('online', on) }
  }, [dados?.revisao?.id])  // eslint-disable-line react-hooks/exhaustive-deps
  const desfazerRefazer = (acao: 'desfazer' | 'refazer') => { fila.current = fila.current.then(() => desfazerOuRefazer(acao)).catch(() => undefined) }
  const desfazerOuRefazer = async (acao: 'desfazer' | 'refazer') => {
    try { await api(`${S}/revisoes/${estado.current.rev}/${acao}`, { body: { versao_base: estado.current.versao } }); setErro(''); await recarregarCena() }
    catch (e: any) { setErro(e.message) }
  }

  // mexer numa articulação: testa a colisão do caminho; modo "impedir" para no primeiro toque, "avisar" avisa
  const mexerJunta = (chave: string, junta: string, valor: number) => {
    const e = ed.current, n = e?.nos.get(chave)
    if (!e || !n) return
    const t = e.testarJunta(chave, junta, valor)
    let v = valor
    if (!t.livre) {
      if ((n.propriedades?.colisao ?? 'AVISO') === 'ESTRITO') { v = t.ultimoLivre; setAvisos([`Parou antes de bater em ${t.com.join(', ')}`]) }
      else setAvisos([`Ao mexer, bate em ${t.com.join(', ')}`])
    }
    comando('junta.definir', { chave, junta, valor: v })
  }

  // o palco nasce quando os dados chegam e morre ao sair da tela
  useEffect(() => () => { ed.current?.destruir(); ed.current = null }, [])
  useEffect(() => {
    if (!dados || !host.current) return
    if (!ed.current) {
      const e = new EditorCena(host.current); ed.current = e
      e.obterModelo = baixarModelo
      e.obterArquivoCatalogo = baixarArquivoCatalogo
      e.aoSelecionar = s => setSel(s)
      e.aoSoltar = (s, posicao_mm, rotacao_q) => {
        if (!s) return
        if (s.componente) comando('componente.ajustar', { chave: s.chave, componente: s.componente, alteracoes: { posicao_mm, rotacao_q } })
        else comando('no.transformar', { chave: s.chave, posicao_mm, rotacao_q })
      }
      e.aoSoltarParede = (s, d) => {
        if (s?.parede == null) return
        const amb = e.nos.get(s.chave)
        if (!amb) return
        const cfg = (amb.propriedades.paredes ?? [])[s.parede] ?? {}, H = cfg.altura_mm ?? amb.propriedades.pe_direito_mm ?? 2700
        let mudou = false
        if (Math.abs(d.deslocamento_mm) >= 0.5) { comando('parede.mover', { chave: s.chave, parede: s.parede, deslocamento_mm: arred(d.deslocamento_mm) }); mudou = true }
        if (Math.abs(d.altura_mm - H) >= 0.5) { comando('parede.ajustar', { chave: s.chave, parede: s.parede, altura_mm: arred(d.altura_mm) }); mudou = true }
        if (!mudou) e.montar([...e.nos.values()])
      }
      e.aoSoltarAbertura = (s, d) => { if (s) comando('no.propriedades', { chave: s.chave, propriedades: { distancia_mm: arred(d.distancia_mm), peitoril_mm: arred(d.peitoril_mm) } }) }
      e.aoSoltarJunta = (chave, junta, valor) => mexerJunta(chave, junta, valor)
      e.aoQuadro = () => {  // a barrinha acompanha o objeto na tela
        const b = barra.current
        if (!b) return
        const p = e.selecao && !e.somenteNavegar ? e.telaDe() : null
        if (!p) { b.style.display = 'none'; return }
        b.style.display = ''
        const meia = b.offsetWidth / 2, larg = host.current?.clientWidth ?? 0  // não deixa a barrinha sair do palco
        const x = Math.max(meia + 8, Math.min(larg - meia - 8, p.x)), y = Math.max(b.offsetHeight + 22, p.y)
        b.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px) translate(-50%, calc(-100% - 14px))`
      }
      new ResizeObserver(() => e.ajustar()).observe(host.current)
      e.montar(dados.nos); e.enquadrar()
    } else {
      const antes = [...ed.current.nos.values()].filter(n => n.tipo === 'AMBIENTE').length
      ed.current.montar(dados.nos)
      if (dados.nos.filter(n => n.tipo === 'AMBIENTE').length > antes) ed.current.enquadrar()  // ambiente novo: enquadra
    }
    ed.current.editavel = dados.editavel
    const c: Record<string, Componente[]> = {}
    dados.nos.filter(n => n.tipo === 'OBJETO' || n.tipo === 'ABERTURA').forEach(n => { c[n.chave] = ed.current!.componentes(n.chave) })
    setComps(c)
  }, [dados])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (ed.current) ed.current.passoMm = passoMm }, [passoMm, dados])
  useEffect(() => { if (avisos.length) { const t = setTimeout(() => setAvisos([]), 6000); return () => clearTimeout(t) } }, [avisos])

  // tela cheia: só navegação
  useEffect(() => {
    const mudou = () => {
      const cheia = document.fullscreenElement === palco.current
      setTelaCheia(cheia)
      if (ed.current) { ed.current.somenteNavegar = cheia; if (cheia) ed.current.selecionar(null) }
    }
    document.addEventListener('fullscreenchange', mudou)
    return () => document.removeEventListener('fullscreenchange', mudou)
  }, [])
  const entrarTelaCheia = () => {
    const el = palco.current
    const fallback = () => { setTelaCheia(true); if (ed.current) { ed.current.somenteNavegar = true; ed.current.selecionar(null) } }
    if (el?.requestFullscreen) el.requestFullscreen().catch(fallback)
    else fallback()
  }
  const sairTelaCheia = () => {
    if (document.fullscreenElement) document.exitFullscreen()
    setTelaCheia(false); if (ed.current) ed.current.somenteNavegar = false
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
  const caminho = useMemo(() => {
    const c = new Set<string>()
    let n = no
    while (n) { c.add(n.chave); n = n.pai ? porChave.get(n.pai) ?? null : null }
    if (!sel?.componente && no) c.delete(no.chave)
    return c
  }, [no, sel, porChave])
  const editavel = !!dados?.editavel
  const livre = editavel && !!no && !no.bloqueado
  const ambienteDe = (n: No | null): No | null => { let x = n; while (x && x.tipo !== 'AMBIENTE') x = x.pai ? porChave.get(x.pai) ?? null : null; return x }
  const destino = (): No | null => {
    let n: No | null = no
    while (n && n.tipo !== 'AMBIENTE' && n.tipo !== 'GRUPO') n = n.pai ? porChave.get(n.pai) ?? null : null
    return n ?? nos.find(x => x.tipo === 'AMBIENTE') ?? null
  }
  const centro = (amb: No | null) => {
    const c: number[][] = amb?.propriedades?.contorno_mm ?? []
    return c.length ? [c.reduce((s, p) => s + p[0], 0) / c.length, c.reduce((s, p) => s + p[1], 0) / c.length, 0] : [0, 0, 0]
  }
  const encaixados = (n: No) => nos.filter(x => x.pai === n.chave && x.propriedades?.encaixe)

  // ações rápidas (barrinha e teclado)
  const girar = (n: No, graus: number) => comando('no.transformar', { chave: n.chave, rotacao_q: qGiroZ(n.rotacao_q, graus) })
  const duplicar = (n: No) => comando('no.duplicar', { chave: n.chave, deslocamento_mm: n.tipo === 'ABERTURA' ? [0, 0, 0] : [Math.min(1500, (n.dimensoes_mm?.[0] ?? 500) + 100), 0, 0] })
  const excluir = (n: No) => {
    if (n.tipo === 'OBJETO' && encaixados(n).length) { setModal({ remover: n }); return }
    comando('no.remover', { chave: n.chave }); ed.current?.selecionar(null)
  }
  const encostar = (n: No) => {
    const r = ed.current?.encostarNaParede(n.chave)
    if (r) comando('no.transformar', { chave: n.chave, ...r }); else setAvisos(['Nenhuma parede por perto para encostar'])
  }
  const abrirFechar = (n: No, junta?: string) => {
    const js = Object.entries(n.definicao?.juntas ?? {}).filter(([k, j]) => junta ? k === junta : (j as any).abre !== false)
    if (!js.length) return
    const aberto = js.some(([k]) => Number(n.componentes?.[k]?.junta ?? 0) > 0)
    js.forEach(([k, j]) => mexerJunta(n.chave, k, aberto ? Math.max(j.min, 0) : j.unidade === 'graus' ? Math.min(90, j.max) : j.max))
  }

  // teclado
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.closest?.('input,select,textarea') || telaCheia) return
      const k = e.key.toLowerCase()
      if ((e.ctrlKey || e.metaKey) && k === 'z') { e.preventDefault(); desfazerRefazer(e.shiftKey ? 'refazer' : 'desfazer'); return }
      if ((e.ctrlKey || e.metaKey) && k === 'y') { e.preventDefault(); desfazerRefazer('refazer'); return }
      if (k === 'escape') { ed.current?.subirNivel(); return }
      if (!sel || !livre || !no) return
      const passo = passoMm || 1
      if ((e.ctrlKey || e.metaKey) && k === 'd') { e.preventDefault(); duplicar(no); return }
      if (sel.parede != null) {
        if (k === 'arrowup' || k === 'arrowdown') { e.preventDefault(); comando('parede.mover', { chave: sel.chave, parede: sel.parede, deslocamento_mm: k === 'arrowup' ? passo : -passo }) }
        return
      }
      if (no.tipo === 'ABERTURA' && !sel.componente) {
        const pp = no.propriedades, mv: Record<string, [string, number]> = { arrowleft: ['distancia_mm', -passo], arrowright: ['distancia_mm', passo], arrowup: ['peitoril_mm', passo], arrowdown: ['peitoril_mm', -passo] }
        if (mv[k]) { e.preventDefault(); comando('no.propriedades', { chave: no.chave, propriedades: { [mv[k][0]]: (pp[mv[k][0]] ?? 0) + mv[k][1] } }); return }
      }
      if (k === 'delete' || k === 'backspace') { if (!sel.componente) { e.preventDefault(); excluir(no) } return }
      if (no.tipo === 'OBJETO' && !sel.componente && (k === 'r' || k === ' ')) { e.preventDefault(); girar(no, e.shiftKey ? 90 : -90); return }
      const d: Record<string, number[]> = { arrowleft: [-passo, 0], arrowright: [passo, 0], arrowup: [0, passo], arrowdown: [0, -passo] }
      if (d[k] && no.tipo === 'OBJETO' && !sel.componente) {
        e.preventDefault()
        comando('no.transformar', { chave: no.chave, posicao_mm: [no.posicao_mm[0] + d[k][0], no.posicao_mm[1] + d[k][1], no.posicao_mm[2]] })
      }
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  })

  if (!dados) return erro ? <div className="erro">{erro}</div> : <p className="muted">Carregando o editor…</p>

  // ---- árvore --------------------------------------------------------------------------------------------------------
  const Arvore = ({ n, nivel }: { n: No; nivel: number }) => {
    const aberto = abertos.has(n.chave) || nivel < 3 || caminho.has(n.chave)
    const kids = (filhos.get(n.chave) ?? []).filter(k => k.tipo !== 'ABERTURA')
    const cs = (n.tipo === 'OBJETO' || n.tipo === 'ABERTURA') && (caminho.has(n.chave) || abertos.has(n.chave)) ? comps[n.chave] ?? [] : []
    const temComps = (comps[n.chave] ?? []).length > 0
    const nParedes = n.tipo === 'AMBIENTE' ? (n.propriedades.contorno_mm ?? []).length : 0
    const alternar = () => setAbertos(a => { const b = new Set(a); b.has(n.chave) ? b.delete(n.chave) : b.add(n.chave); return b })
    const ativo = sel?.chave === n.chave && !sel.componente && sel.parede == null
    const temFilhos = kids.length > 0 || temComps || nParedes > 0
    return <li>
      <div className={`stu-no${ativo ? ' ativo' : ''}${n.visivel ? '' : ' oculto'}`} style={{ paddingLeft: nivel * 12 }}>
        {temFilhos ? <button className="stu-seta" aria-label={aberto ? 'Recolher' : 'Expandir'} onClick={alternar}>{aberto ? '▾' : '▸'}</button> : <span className="stu-seta" />}
        <button className="stu-nome" onClick={() => ed.current?.selecionar({ chave: n.chave })} title={ROTULO_TIPO[n.tipo]}>{n.nome}{n.propriedades?.encaixe && <small className="muted"> · encaixado</small>}</button>
        {n.tipo !== 'IMOVEL' && n.tipo !== 'PAVIMENTO' && <>
          <button className="stu-ico" disabled={!editavel} title={n.visivel ? 'Ocultar' : 'Mostrar'} onClick={() => comando('no.visibilidade', { chave: n.chave, visivel: !n.visivel })}>{n.visivel ? '◉' : '○'}</button>
          <button className="stu-ico" disabled={!editavel} title={n.bloqueado ? 'Destravar' : 'Travar'} onClick={() => comando('no.bloquear', { chave: n.chave, bloqueado: !n.bloqueado })}>{n.bloqueado ? '■' : '□'}</button>
        </>}
      </div>
      {(aberto || cs.length > 0) && temFilhos && <ul>
        {cs.map(c => <ArvoreComp key={c.chave} n={n} c={c} nivel={nivel + 1} />)}
        {aberto && Array.from({ length: nParedes }, (_, i) => <ArvoreParede key={`parede-${i}`} n={n} i={i} nivel={nivel + 1} />)}
        {aberto && kids.map(k => <Arvore key={k.chave} n={k} nivel={nivel + 1} />)}
      </ul>}
    </li>
  }
  const ArvoreParede = ({ n, i, nivel }: { n: No; i: number; nivel: number }) => {
    const c = n.propriedades.contorno_mm, a = c[i], b = c[(i + 1) % c.length]
    const ativo = sel?.chave === n.chave && sel.parede === i
    const vaos = (filhos.get(n.chave) ?? []).filter(x => x.tipo === 'ABERTURA' && x.propriedades.parede === i).sort((x, y) => x.propriedades.distancia_mm - y.propriedades.distancia_mm)
    return <li>
      <div className={`stu-no parede${ativo ? ' ativo' : ''}`} style={{ paddingLeft: nivel * 12 }}>
        <span className="stu-seta" />
        <button className="stu-nome" onClick={() => ed.current?.selecionar({ chave: n.chave, parede: i })}>Parede {i + 1} · {fmt(Math.hypot(b[0] - a[0], b[1] - a[1]), 0)} mm</button>
      </div>
      {vaos.length > 0 && <ul>{vaos.map(v => <Arvore key={v.chave} n={v} nivel={nivel + 1} />)}</ul>}
    </li>
  }
  const ArvoreComp = ({ n, c, nivel }: { n: No; c: Componente; nivel: number }) => {
    const ativo = sel?.chave === n.chave && sel.componente === c.chave, oculto = n.componentes?.[c.chave]?.visivel === false
    return <li>
      <div className={`stu-no comp${ativo ? ' ativo' : ''}${oculto ? ' oculto' : ''}`} style={{ paddingLeft: nivel * 12 }}>
        <span className="stu-seta" />
        <button className="stu-nome" onClick={() => { if (ed.current) { ed.current.dentroDe = n.chave; ed.current.selecionar({ chave: n.chave, componente: c.chave }) } }}>{c.nome}</button>
      </div>
      {c.filhos.length > 0 && <ul>{c.filhos.map(f => <ArvoreComp key={f.chave} n={n} c={f} nivel={nivel + 1} />)}</ul>}
    </li>
  }

  // ---- painel --------------------------------------------------------------------------------------------------------
  const compSel = sel?.componente ? (() => { const busca = (l: Componente[]): Componente | null => { for (const c of l) { if (c.chave === sel.componente) return c; const f = busca(c.filhos); if (f) return f } return null }; return busca(comps[sel.chave] ?? []) })() : null
  const slotsDe = (cs: Componente[]): string[] => [...new Set(cs.flatMap(function todos(c): string[] { return [...c.slots, ...c.filhos.flatMap(todos)] }))]
  const matDe = (a: Partial<Acabamento>) => ({ cor: a.cor, ...(a.rugosidade != null ? { rugosidade: a.rugosidade } : {}), ...(a.metalico != null ? { metalico: a.metalico } : {}), ...(a.transmissao != null ? { transmissao: a.transmissao } : {}) })
  const material = (n: No, slot: string, a: Partial<Acabamento>) => comando('no.material', { chave: n.chave, slot, material: matDe(a) })
  const nomeJunta = (n: No, k: string, j: any) => j.rotulo ?? (function busca(l: Componente[]): string | null { for (const c of l) { if (c.chave === k) return c.nome; const f = busca(c.filhos); if (f) return f } return null })(comps[n.chave] ?? []) ?? k
  const Movimentos = ({ n, so }: { n: No; so?: string }) => {
    const js = Object.entries(n.definicao?.juntas ?? {}).filter(([k]) => !so || k === so)
    if (!js.length) return null
    return <>
      <h4>Movimentos</h4>
      {js.map(([k, j]) => <Movimento key={k} rotulo={nomeJunta(n, k, j)} j={j} valor={Number(n.componentes?.[k]?.junta ?? 0)} desabilitado={!livre} aoMudar={v => mexerJunta(n.chave, k, v)} />)}
      {(n.definicao?.regras ?? []).map(r => <p key={r} className="muted">{r}</p>)}
    </>
  }
  // encaixes disponíveis no mesmo ambiente para o objeto selecionado (categoria aceita)
  const lugares = (n: No) => {
    const amb = ambienteDe(n), cat = n.definicao?.categoria, sub = (n.definicao as any)?.subcategoria
    const out: { pai: No; socket: string; rotulo: string; sk: any }[] = []
    if (!amb || !cat) return out
    nos.filter(x => x.tipo === 'OBJETO' && x.chave !== n.chave && ambienteDe(x)?.chave === amb.chave).forEach(x =>
      Object.entries<any>(x.definicao?.sockets ?? {}).forEach(([k, sk]) => {
        if (sk.aceita.includes(cat) || (sub && sk.aceita.includes(`${cat}:${sub}`))) out.push({ pai: x, socket: k, rotulo: `${x.nome} › ${k.replace(/-/g, ' ')}`, sk })
      }))
    return out
  }
  const encaixar = (n: No, alvo: { pai: No; socket: string; sk: any } | null) => {
    if (!alvo) { const l = ed.current?.lugarSolto(n.chave); if (l) comando('no.encaixar', { chave: n.chave, ...l }); return }
    const sk = alvo.sk
    comando('no.encaixar', { chave: n.chave, pai: alvo.pai.chave, socket: alvo.socket, posicao_mm: [(sk.x[0] + sk.x[1]) / 2, (sk.y[0] + sk.y[1]) / 2, sk.z], rotacao_q: [0, 0, 0, 1] })
  }
  const im = nos.find(x => x.tipo === 'IMOVEL')
  const circuitos = [...new Set(nos.map(x => x.propriedades?.luz?.circuito).filter(Boolean))] as string[]
  const campoNome = (n: No) => <label className="stu-campo">Nome<input defaultValue={n.nome} key={n.chave + n.nome} disabled={!editavel} maxLength={120}
    onBlur={e => { const v = e.target.value.trim(); if (v && v !== n.nome) comando('no.renomear', { chave: n.chave, nome: v }) }} /></label>

  const painelObjeto = (n: No) => {
    const d = n.definicao, pol = d?.politica ?? 'PARAMETRICO', dim = n.dimensoes_mm
    const encaixe = n.propriedades?.encaixe, lista = lugares(n)
    const luzes = Object.keys(d?.luzes ?? {}).length > 0, luz = { ligada: true, dimmer: 100, ...Object.values<any>(d?.luzes ?? {})[0], ...(n.propriedades?.luz ?? {}) }
    return <>
      {campoNome(n)}
      {dim && <>
        <h4>Medidas</h4>
        {pol === 'FIXO' ? <p className="muted">{dim.map(v => fmt(v, 0)).join(' × ')} mm · medida do fabricante (troque o modelo para mudar)</p>
          : pol === 'UNIFORME' ? <Numero rotulo="Altura (muda por igual)" unidade="mm" passo={passoMm} valor={dim[2]} desabilitado={!livre}
            aoMudar={v => { if (v > 0) { const f = v / dim[2]; comando('no.dimensionar', { chave: n.chave, dimensoes_mm: dim.map(x => arred(x * f)) }) } }} />
          : <div className="stu-trio">{['Largura', 'Profund.', 'Altura'].map((r, i) => <Numero key={r} rotulo={r} unidade="mm" passo={passoMm} valor={dim[i]} desabilitado={!livre}
            aoMudar={v => { if (v > 0) { const x = [...dim]; x[i] = v; comando('no.dimensionar', { chave: n.chave, dimensoes_mm: x }) } }} />)}</div>}
      </>}
      <h4>Posição</h4>
      <div className="stu-giro">
        <button className="pequeno" disabled={!livre} onClick={() => girar(n, 90)} title="Girar 90° (Shift+R)">↺ 90°</button>
        <Numero rotulo="Giro" unidade="°" passo={15} valor={arred(giroZ(n.rotacao_q))} desabilitado={!livre}
          aoMudar={v => comando('no.transformar', { chave: n.chave, rotacao_q: qGiroZ(n.rotacao_q, v - giroZ(n.rotacao_q)) })} />
        <button className="pequeno" disabled={!livre} onClick={() => girar(n, -90)} title="Girar 90° (R)">↻ 90°</button>
      </div>
      {!encaixe && <Numero rotulo="Altura do chão" unidade="mm" passo={passoMm} valor={n.posicao_mm[2]} desabilitado={!livre}
        aoMudar={v => comando('no.transformar', { chave: n.chave, posicao_mm: [n.posicao_mm[0], n.posicao_mm[1], v] })} />}
      {Object.entries(d?.variantes ?? {}).map(([op, vals]) => <label key={op} className="stu-campo">{rotuloVar(op)}
        <select value={(n.propriedades?.variantes ?? {})[op] ?? d?.variantes_atuais?.[op] ?? vals[0]} disabled={!livre}
          onChange={e => comando('no.variante', { chave: n.chave, opcao: op, valor: e.target.value })}>
          {vals.map(v => <option key={v} value={v}>{rotuloVar(v, d?.nomes_variantes?.[op])}</option>)}</select></label>)}
      <Movimentos n={n} />
      {slotsDe(comps[n.chave] ?? []).filter(s => s !== 'luz').map(slot => <div key={slot} className="stu-acab"><span>{ROTULO_SLOT[slot] ?? slot}</span>
        <Amostras slot={slot} atual={n.materiais[slot]?.cor} desabilitado={!livre} aoEscolher={a => material(n, slot, a)} /></div>)}
      {(lista.length > 0 || encaixe) && <label className="stu-campo">Colocar em
        <select value={encaixe ? `${n.pai}|${encaixe.socket}` : ''} disabled={!livre} onChange={e => {
          const v = e.target.value
          encaixar(n, v ? lista.find(l => `${l.pai.chave}|${l.socket}` === v) ?? null : null)
        }}><option value="">Solto no ambiente</option>
          {encaixe && !lista.some(l => `${l.pai.chave}|${l.socket}` === `${n.pai}|${encaixe.socket}`) && <option value={`${n.pai}|${encaixe.socket}`}>{porChave.get(n.pai ?? '')?.nome} › {encaixe.socket}</option>}
          {lista.map(l => <option key={`${l.pai.chave}|${l.socket}`} value={`${l.pai.chave}|${l.socket}`}>{l.rotulo}</option>)}</select></label>}
      {luzes && <>
        <h4>Luz</h4>
        <label className="stu-check"><input type="checkbox" checked={luz.ligada !== false} disabled={!livre} onChange={e => comando('luz.ajustar', { chave: n.chave, luz: { ligada: e.target.checked } })} /> Acesa</label>
        <div className="stu-chips">{KELVINS.map(([k, r]) => <button key={k} className={`pequeno${Math.round(luz.temperatura_k) === k ? ' primario' : ''}`} disabled={!livre}
          onClick={() => comando('luz.ajustar', { chave: n.chave, luz: { temperatura_k: k } })}>{k} K · {r}</button>)}</div>
        <Movimento rotulo="Intensidade" j={{ min: 0, max: 100, unidade: '%', passo: 5 }} valor={luz.dimmer ?? 100} desabilitado={!livre} aoMudar={v => comando('luz.ajustar', { chave: n.chave, luz: { dimmer: v } })} />
        <label className="stu-campo">Circuito (interruptor)<input defaultValue={luz.circuito ?? ''} key={n.chave + (luz.circuito ?? '')} disabled={!livre} maxLength={40} placeholder="Ex.: Sala"
          onBlur={e => { if (e.target.value.trim() !== (luz.circuito ?? '')) comando('luz.ajustar', { chave: n.chave, luz: { circuito: e.target.value.trim() } }) }} /></label>
        {Object.values<any>(d?.luzes ?? {})[0]?.regra === 'PORTAS' && <label className="stu-campo">Luz interna<select value={luz.modo ?? 'PORTAS'} disabled={!livre}
          onChange={e => comando('luz.ajustar', { chave: n.chave, luz: { modo: e.target.value } })}><option value="PORTAS">Acende com a porta aberta</option><option value="LIGADA">Sempre acesa (apresentação)</option><option value="DESLIGADA">Apagada</option></select></label>}
      </>}
      <label className="stu-campo">Quando encostar em outro objeto<select value={n.propriedades?.colisao ?? 'AVISO'} disabled={!livre} onChange={e => comando('no.colisao', { chave: n.chave, modo: e.target.value })}>
        <option value="AVISO">Avisar</option><option value="ESTRITO">Impedir</option><option value="LIVRE">Não verificar</option></select></label>
      <details className="stu-fino"><summary>Ajuste fino</summary>
        <div className="stu-trio">{['X', 'Y', 'Z'].map((eixo, i) => <Numero key={eixo} rotulo={eixo} unidade="mm" passo={passoMm} valor={n.posicao_mm[i]} desabilitado={!livre}
          aoMudar={v => { const p = [...n.posicao_mm]; p[i] = v; comando('no.transformar', { chave: n.chave, posicao_mm: p }) }} />)}</div>
        <div className="stu-trio">{['Incl. X', 'Incl. Y'].map((r, i) => <Numero key={r} rotulo={r} unidade="°" passo={1} valor={arred(grausDeQ(n.rotacao_q)[i])} desabilitado={!livre}
          aoMudar={v => { const g = grausDeQ(n.rotacao_q); g[i] = v; comando('no.transformar', { chave: n.chave, rotacao_q: qDeGraus(g) }) }} />)}</div>
      </details>
    </>
  }

  const inserirAbertura = (n: No, i: number, t: string) => {
    const c: number[][] = n.propriedades.contorno_mm, a = c[i], b = c[(i + 1) % c.length], L = Math.hypot(b[0] - a[0], b[1] - a[1])
    const dim = DIM_ABERTURA[t], qtd = nos.filter(x => x.tipo === 'ABERTURA' && x.pai === n.chave && x.propriedades.tipo_abertura === t).length
    comando('no.criar', { tipo: 'ABERTURA', pai: n.chave, nome: `${ROTULO_ABERTURA[t]} ${qtd + 1}`, dimensoes_mm: dim, propriedades: { tipo_abertura: t, parede: i, distancia_mm: Math.max(0, arred((L - dim[0]) / 2)) } })
  }

  const painelParede = (n: No, i: number) => {
    const c: number[][] = n.propriedades.contorno_mm, k = c.length, a = c[i], b = c[(i + 1) % k]
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]), cfg = (n.propriedades.paredes ?? [])[i] ?? {}
    const H = cfg.altura_mm ?? n.propriedades.pe_direito_mm ?? 2700, E = cfg.espessura_mm ?? 120
    return <>
      <h3>Parede {i + 1}</h3>
      <p className="muted">Arraste a parede para empurrar (as vizinhas esticam); a bolinha no alto muda a altura.</p>
      <div className="stu-trio">
        <Numero rotulo="Comprimento" unidade="mm" passo={passoMm} valor={L} desabilitado={!livre}
          aoMudar={v => { if (v > 0) comando('parede.vertice', { chave: n.chave, vertice: (i + 1) % k, posicao_mm: [arred(a[0] + (b[0] - a[0]) * v / L), arred(a[1] + (b[1] - a[1]) * v / L)] }) }} />
        <Numero rotulo="Altura" unidade="mm" passo={passoMm} valor={H} desabilitado={!livre} aoMudar={v => comando('parede.ajustar', { chave: n.chave, parede: i, altura_mm: v })} />
        <Numero rotulo="Espessura" unidade="mm" passo={passoMm} valor={E} desabilitado={!livre} aoMudar={v => comando('parede.ajustar', { chave: n.chave, parede: i, espessura_mm: v })} />
      </div>
      <div className="stu-acab"><span>Acabamento</span><Amostras slot="paredes" atual={cfg.cor ?? n.materiais.paredes?.cor} desabilitado={!livre} aoEscolher={x => comando('parede.ajustar', { chave: n.chave, parede: i, cor: x.cor })} /></div>
      {livre && <>
        <h4>Inserir nesta parede</h4>
        <div className="botoes">{Object.keys(DIM_ABERTURA).map(t => <button key={t} className="pequeno" onClick={() => inserirAbertura(n, i, t)}>{ROTULO_ABERTURA[t]}</button>)}</div>
        <div className="botoes">
          <button className="pequeno" onClick={() => comando('parede.dividir', { chave: n.chave, parede: i, distancia_mm: arred(L / 2) })}>Dividir no meio</button>
          {k > 3 && <button className="pequeno" onClick={() => { comando('parede.unir', { chave: n.chave, vertice: (i + 1) % k }); ed.current?.selecionar({ chave: n.chave }) }}>Unir com a próxima</button>}
          <button className="pequeno" disabled={!Object.keys(cfg).length} onClick={() => comando('parede.ajustar', { chave: n.chave, parede: i, altura_mm: null, espessura_mm: null, cor: null })}>Voltar ao padrão</button>
        </div>
        <details className="stu-fino"><summary>Ajuste fino</summary>
          <Numero key={`desl-${dados.revisao.versao_cena}`} rotulo="Empurrar (+ para fora, − para dentro)" unidade="mm" passo={passoMm} valor={0} desabilitado={!livre}
            aoMudar={v => { if (v) comando('parede.mover', { chave: n.chave, parede: i, deslocamento_mm: v }) }} />
        </details>
      </>}
    </>
  }

  const painelAbertura = (n: No) => {
    const pp = n.propriedades, dim = n.dimensoes_mm ?? DIM_ABERTURA[pp.tipo_abertura]
    const prop = (campo: string, v: any) => comando('no.propriedades', { chave: n.chave, propriedades: { [campo]: v } })
    return <>
      <label className="stu-campo">Tipo<select value={pp.tipo_abertura} disabled={!livre} onChange={e => prop('tipo_abertura', e.target.value)}>
        {Object.entries(ROTULO_ABERTURA).map(([k, r]) => <option key={k} value={k}>{r}</option>)}</select></label>
      <p className="muted">Na parede {pp.parede + 1}. Arraste para correr ao longo da parede.</p>
      <div className="stu-trio">
        <Numero rotulo="Largura" unidade="mm" passo={passoMm} valor={dim[0]} desabilitado={!livre} aoMudar={v => { if (v > 0) comando('no.dimensionar', { chave: n.chave, dimensoes_mm: [v, dim[1], dim[2]] }) }} />
        <Numero rotulo="Altura" unidade="mm" passo={passoMm} valor={dim[2]} desabilitado={!livre} aoMudar={v => { if (v > 0) comando('no.dimensionar', { chave: n.chave, dimensoes_mm: [dim[0], dim[1], v] }) }} />
        <Numero rotulo="Peitoril" unidade="mm" passo={passoMm} valor={pp.peitoril_mm ?? 0} desabilitado={!livre} aoMudar={v => prop('peitoril_mm', v)} />
      </div>
      <Numero rotulo="Distância do canto" unidade="mm" passo={passoMm} valor={pp.distancia_mm ?? 0} desabilitado={!livre} aoMudar={v => prop('distancia_mm', v)} />
      {pp.tipo_abertura === 'PORTA' && <div className="stu-trio">
        <label className="stu-campo">Dobradiça<select value={pp.lado ?? 'ESQUERDA'} disabled={!livre} onChange={e => prop('lado', e.target.value)}><option value="ESQUERDA">Esquerda</option><option value="DIREITA">Direita</option></select></label>
        <label className="stu-campo">Folhas<select value={pp.folhas ?? 1} disabled={!livre} onChange={e => prop('folhas', +e.target.value)}><option value={1}>1</option><option value={2}>2</option></select></label>
      </div>}
      <Movimentos n={n} />
      {slotsDe(comps[n.chave] ?? []).map(slot => <div key={slot} className="stu-acab"><span>{ROTULO_SLOT[slot] ?? slot}</span>
        <Amostras slot={slot} atual={n.materiais[slot]?.cor} desabilitado={!livre} aoEscolher={a => material(n, slot, a)} /></div>)}
    </>
  }

  const painelAmbiente = (n: No) => {
    const c: number[][] = n.propriedades.contorno_mm ?? []
    const area = Math.abs(c.reduce((s, p, i) => s + p[0] * c[(i + 1) % c.length][1] - c[(i + 1) % c.length][0] * p[1], 0)) / 2e6
    return <>
      {campoNome(n)}
      <p className="muted">{fmt(area, 2)} m² · {c.length} paredes. Clique numa parede para mexer nela.</p>
      <Numero rotulo="Pé-direito" unidade="mm" passo={10} valor={n.propriedades.pe_direito_mm ?? 2700} desabilitado={!livre}
        aoMudar={v => comando('no.propriedades', { chave: n.chave, propriedades: { pe_direito_mm: v } })} />
      <div className="stu-acab"><span>Piso</span><Amostras slot="piso" atual={n.materiais.piso?.cor} desabilitado={!livre} aoEscolher={a => material(n, 'piso', a)} /></div>
      <div className="stu-acab"><span>Paredes</span><Amostras slot="paredes" atual={n.materiais.paredes?.cor} desabilitado={!livre} aoEscolher={a => material(n, 'paredes', a)} /></div>
    </>
  }

  const painelComponente = (n: No) => {
    const k = sel!.componente!, temJunta = !!n.definicao?.juntas?.[k], alt = n.componentes?.[k] ?? {}
    return <>
      <h3>{compSel?.nome ?? k}</h3>
      <p className="muted">Peça de {n.nome}. {temJunta ? 'Arraste a peça na cena (ou duplo clique) para abrir e fechar.' : 'As mudanças valem só para este objeto.'}</p>
      {temJunta && <Movimentos n={n} so={k} />}
      {(compSel?.slots ?? []).filter(s => s !== 'luz').map(slot => <div key={slot} className="stu-acab"><span>{ROTULO_SLOT[slot] ?? slot}</span>
        <Amostras slot={slot} desabilitado={!livre} atual={alt.materiais?.[slot]?.cor ?? n.materiais[slot]?.cor}
          aoEscolher={a => comando('componente.ajustar', { chave: n.chave, componente: k, alteracoes: { materiais: { ...(alt.materiais ?? {}), [slot]: matDe(a) } } })} /></div>)}
      {editavel && <div className="botoes">
        <button className="pequeno" disabled={!livre} onClick={() => comando('componente.ajustar', { chave: n.chave, componente: k, alteracoes: { visivel: alt.visivel === false ? null : false } })}>
          {alt.visivel === false ? 'Mostrar peça' : 'Esconder peça'}</button>
        <button className="pequeno" disabled={!livre || !alt.materiais} onClick={() => comando('componente.ajustar', { chave: n.chave, componente: k, alteracoes: { materiais: null } })}>Cor original</button>
        <button className="pequeno" onClick={() => ed.current?.subirNivel()}>Voltar ao objeto (Esc)</button>
      </div>}
    </>
  }

  const painelVazio = () => <>
    <h3>Como mexer</h3>
    <ul className="stu-dicas">
      <li><b>Arraste</b> um móvel para mover; perto da parede ele encosta sozinho.</li>
      <li>O <b>anel</b> em volta do selecionado gira (de 15 em 15°; Shift solta); <b>R</b> gira 90°.</li>
      <li><b>Arraste a parede</b> para empurrá-la; a bolinha no alto muda a altura.</li>
      <li><b>Duplo clique</b> numa porta, gaveta ou janela abre e fecha; dentro do objeto, arraste a peça.</li>
      <li>Câmera: arraste o fundo para girar, botão direito para deslocar, roda para aproximar.</li>
    </ul>
    {editavel && im && <>
      <h4>Cena de luz</h4>
      <div className="stu-chips">{([['DIA', 'Dia'], ['NOITE', 'Noite'], ['ACONCHEGO', 'Aconchego']] as const).map(([k, r]) =>
        <button key={k} className={`pequeno${(im.propriedades?.iluminacao?.preset ?? 'DIA') === k ? ' primario' : ''}`} onClick={() => comando('cena.iluminacao', { preset: k })}>{r}</button>)}</div>
      {circuitos.length > 0 && <><h4>Interruptores</h4>
        {circuitos.map(c => <label key={c} className="stu-check"><input type="checkbox" checked={im.propriedades?.circuitos?.[c] !== false}
          onChange={e => comando('circuito.definir', { circuito: c, ligado: e.target.checked })} /> {c}</label>)}</>}
    </>}
  </>

  const raizes = filhos.get(null) ?? []
  const juntaSel = no && sel?.componente ? no.definicao?.juntas?.[sel.componente] : null

  return <div className="stu-editor">
    <div className="stu-barra">
      <Link to={`/studio/projetos/${id}`} className="stu-voltar">‹ {projeto?.codigo} · {projeto?.nome}</Link>
      <span className="muted">{editavel ? `versão ${dados.revisao.versao_cena}` : 'somente leitura'}</span>
      <div className="stu-grupo">
        <button disabled={!editavel} onClick={() => desfazerRefazer('desfazer')} title="Desfazer (Ctrl+Z)">↶ Desfazer</button>
        <button disabled={!editavel} onClick={() => desfazerRefazer('refazer')} title="Refazer (Ctrl+Shift+Z)">↷ Refazer</button>
      </div>
      <div className="stu-grupo">
        <button disabled={!editavel} onClick={() => setModal('ambiente')}>+ Ambiente</button>
        <button className="primario" disabled={!editavel || !nos.some(n => n.tipo === 'AMBIENTE')} onClick={() => setModal('objeto')}>+ Objeto</button>
      </div>
      <div className="stu-grupo stu-alterna" role="group" aria-label="Vista">
        <button className={planta ? '' : 'ativo'} onClick={() => { setPlanta(false); ed.current?.vista(false) }}>3D</button>
        <button className={planta ? 'ativo' : ''} onClick={() => { setPlanta(true); ed.current?.vista(true) }}>Planta</button>
      </div>
      <button onClick={entrarTelaCheia} title="Só navegação, sem edição">⛶ Tela cheia</button>
      <button disabled={!editavel} onClick={() => setModal('render')} title="Imagem em alta resolução desta vista">Render</button>
      <button disabled={!editavel} onClick={() => setModal('versao')}>Salvar versão</button>
      {pendentes > 0 && <span className="stu-pend" title="Serão enviadas quando a conexão voltar">{pendentes} alteração(ões) aguardando conexão</span>}
      <div className="stu-mais">
        <button onClick={() => setMais(m => !m)} aria-expanded={mais}>Mais ▾</button>
        {mais && <div className="stu-menu" onMouseLeave={() => setMais(false)}>
          <button disabled={!editavel || !destino()} onClick={() => { setMais(false); const d = destino(); if (d) comando('no.criar', { tipo: 'GRUPO', pai: d.chave, nome: 'Grupo' }) }}>Novo grupo</button>
          <button disabled={!editavel} onClick={() => { setMais(false); setModal('importar') }}>Trazer ambiente do Ambientes 3D</button>
          <button onClick={() => { setMais(false); ed.current?.enquadrar() }}>Enquadrar tudo</button>
          <button onClick={() => { setMais(false); const a = document.createElement('a'); a.href = ed.current!.imagem(1920, 1080); a.download = `${projeto?.codigo ?? 'cena'}.jpg`; a.click() }}>Salvar imagem (Full HD)</button>
          <label className="stu-check"><input type="checkbox" checked={cortar} onChange={e => { setCortar(e.target.checked); if (ed.current) ed.current.cortar = e.target.checked }} /> Cortar paredes da frente</label>
          <label className="stu-campo">Passo ao arrastar<select value={passoMm} onChange={e => setPassoMm(+e.target.value)}>{PASSOS_MM.map(p => <option key={p} value={p}>{p} mm</option>)}</select></label>
          <button onClick={() => { setMais(false); setArvoreAberta(a => !a) }}>{arvoreAberta ? 'Esconder' : 'Mostrar'} a lista de itens</button>
        </div>}
      </div>
    </div>
    {erro && <div className="erro" onClick={() => setErro('')}>{erro}</div>}
    {avisos.length > 0 && <div className="stu-aviso" onClick={() => setAvisos([])}>{avisos.join(' · ')}</div>}
    <div className={`stu-corpo${arvoreAberta ? '' : ' sem-arvore'}`}>
      {arvoreAberta && <aside className="stu-arvore"><ul>{raizes.map(n => <Arvore key={n.chave} n={n} nivel={0} />)}</ul></aside>}
      <div ref={palco} className={`stu-palco-wrap${telaCheia ? ' cheia' : ''}`}>
        <div ref={host} className="stu-palco" />
        {!telaCheia && no && sel && editavel && <div ref={barra} className="stu-flutuante" style={{ display: 'none' }} onPointerDown={e => e.stopPropagation()}>
          {sel.parede != null ? <>
            <button disabled={!livre} onClick={() => inserirAbertura(no, sel.parede!, 'PORTA')}>+ Porta</button>
            <button disabled={!livre} onClick={() => inserirAbertura(no, sel.parede!, 'JANELA')}>+ Janela</button>
          </> : sel.componente ? <>
            {juntaSel && <button disabled={!livre} onClick={() => abrirFechar(no, sel.componente)}>Abrir / fechar</button>}
            <button onClick={() => ed.current?.subirNivel()}>Voltar ao objeto</button>
          </> : no.tipo === 'OBJETO' ? <>
            <button disabled={!livre} title="Girar 90° (R)" onClick={() => girar(no, -90)}>↻ 90°</button>
            <button disabled={!livre} onClick={() => encostar(no)}>Encostar na parede</button>
            {Object.keys(no.definicao?.juntas ?? {}).length > 0 && <button disabled={!livre} onClick={() => abrirFechar(no)}>Abrir / fechar</button>}
            {(comps[no.chave] ?? []).length > 0 && <button onClick={() => { if (ed.current) ed.current.dentroDe = no.chave; setAbertos(a => new Set(a).add(no.chave)) }} title="Escolher uma peça (porta, gaveta, puxador…)">Peças</button>}
            <button disabled={!livre} title="Duplicar (Ctrl+D)" onClick={() => duplicar(no)}>Duplicar</button>
            <button disabled={!editavel} onClick={() => comando('no.bloquear', { chave: no.chave, bloqueado: !no.bloqueado })}>{no.bloqueado ? 'Destravar' : 'Travar'}</button>
            <button className="perigo" disabled={!livre} title="Excluir (Delete)" onClick={() => excluir(no)}>Excluir</button>
          </> : no.tipo === 'ABERTURA' ? <>
            {Object.keys(no.definicao?.juntas ?? {}).length > 0 && <button disabled={!livre} onClick={() => abrirFechar(no)}>Abrir / fechar</button>}
            <button disabled={!livre} onClick={() => duplicar(no)}>Duplicar</button>
            <button className="perigo" disabled={!livre} onClick={() => excluir(no)}>Excluir</button>
          </> : null}
        </div>}
        {telaCheia && <div className="stu-cheia-barra">
          <button onClick={() => { const v = !planta; setPlanta(v); ed.current?.vista(v) }}>{planta ? '3D' : 'Planta'}</button>
          <button onClick={() => ed.current?.enquadrar()}>Enquadrar</button>
          <button className="primario" onClick={sairTelaCheia}>Sair da tela cheia</button>
          <span>Arraste para girar · botão direito desloca · roda aproxima</span>
        </div>}
      </div>
      <aside className="stu-props">
        {!no && painelVazio()}
        {no && sel?.parede != null && painelParede(no, sel.parede)}
        {no && sel?.componente && painelComponente(no)}
        {no && !sel?.componente && sel?.parede == null && <>
          <h3>{no.tipo === 'OBJETO' ? no.nome : ROTULO_TIPO[no.tipo]}{no.bloqueado && ' (travado)'}</h3>
          {no.tipo === 'OBJETO' && painelObjeto(no)}
          {no.tipo === 'ABERTURA' && painelAbertura(no)}
          {no.tipo === 'AMBIENTE' && painelAmbiente(no)}
          {no.tipo === 'GRUPO' && campoNome(no)}
          {editavel && (no.tipo === 'AMBIENTE' || no.tipo === 'GRUPO') && <div className="botoes">
            <button className="pequeno" disabled={no.bloqueado} onClick={() => comando('no.duplicar', { chave: no.chave, deslocamento_mm: [500, 0, 0] })}>Duplicar</button>
            <button className="pequeno perigo" disabled={no.bloqueado} onClick={() => { comando('no.remover', { chave: no.chave }); ed.current?.selecionar(null) }}>Excluir</button>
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
    {modal === 'objeto' && <InserirObjeto selecionado={no?.tipo === 'OBJETO' && !sel?.componente ? no : null} aoFechar={() => setModal(null)} aoEscolher={(o, dentro) => {
      setModal(null)
      if (dentro) {  // direto num encaixe do objeto selecionado (prateleira, gaveta, vaso, borda…)
        const sk = dentro.sk
        comando('no.criar', { tipo: 'OBJETO', pai: dentro.pai.chave, nome: o.nome, modelo: o.modelo, dimensoes_mm: o.dimensoes_mm, socket: dentro.socket,
          posicao_mm: [(sk.x[0] + sk.x[1]) / 2, (sk.y[0] + sk.y[1]) / 2, sk.z] })
        return
      }
      const d = destino(), amb = d ? ambienteDe(d) : null
      if (!d) return
      const z = ['PENDENTE', 'SPOT'].includes((o.modelo.split(':')[1] ?? '').toUpperCase()) ? (amb?.propriedades?.pe_direito_mm ?? 2700) - o.dimensoes_mm[2] : 0
      const c = d.tipo === 'AMBIENTE' ? centro(d) : [0, 0, 0]
      comando('no.criar', { tipo: 'OBJETO', pai: d.chave, nome: o.nome, modelo: o.modelo, produto_id: o.produto_id ?? null, posicao_mm: [c[0], c[1], z], dimensoes_mm: o.dimensoes_mm })
    }} />}
    {modal === 'importar' && <TrazerAmbiente aoFechar={() => setModal(null)} aoEscolher={async aid => {
      setModal(null)
      const pav = nos.find(n => n.tipo === 'PAVIMENTO')
      if (!pav) return
      try { await api(`${S}/revisoes/${estado.current.rev}/importar-ambiente`, { body: { ambiente_id: aid, pai: pav.chave, versao_base: estado.current.versao, comando_id: novoId() } }); await recarregarCena(); ed.current?.enquadrar() }
      catch (e: any) { setErro(e.message) }
    }} />}
    {modal === 'render' && <PedirRender aoFechar={() => setModal(null)} aoPedir={async (nome, largura, altura) => {
      setModal(null)
      try {
        const job = await api<any>(`${S}/revisoes/${estado.current.rev}/renders`, { body: { nome, largura, altura, camera: ed.current!.camera_atual() } })
        setAvisos([`Render "${nome}" em andamento…`])
        const blob = await renderizar(job)
        const fd = new FormData(); fd.append('imagem', blob, 'render.jpg')
        await api(`${S}/renders/${job.id}/resultado`, { form: fd })
        setAvisos([`Render "${nome}" pronto: está nos arquivos do projeto (aba Renders)`])
      } catch (e: any) { setErro(e.message) }
    }} />}
    {modal === 'versao' && <NomeVersao aoFechar={() => setModal(null)} aoSalvar={async nome => {
      setModal(null)
      try { await api(`${S}/revisoes/${estado.current.rev}/salvar-versao`, { body: { nome } }); await carregar() } catch (e: any) { setErro(e.message) }
    }} />}
    {modal && typeof modal === 'object' && 'remover' in modal && <Modal titulo={`Excluir ${modal.remover.nome}`} onFechar={() => setModal(null)} estreito>
      <p>{modal.remover.nome} tem {encaixados(modal.remover).length} item(ns) dentro: {encaixados(modal.remover).map(x => x.nome).join(', ')}.</p>
      <div className="botoes">
        <button onClick={() => setModal(null)}>Cancelar</button>
        <button onClick={() => {
          const n = modal.remover, soltar: Record<string, any> = {}
          encaixados(n).forEach(x => { const l = ed.current?.lugarSolto(x.chave); if (l) soltar[x.chave] = l })
          setModal(null); comando('no.remover', { chave: n.chave, conteudo: 'SOLTAR', soltar }); ed.current?.selecionar(null)
        }}>Excluir e deixar os itens no lugar</button>
        <button className="perigo" onClick={() => { const n = modal.remover; setModal(null); comando('no.remover', { chave: n.chave, conteudo: 'REMOVER' }); ed.current?.selecionar(null) }}>Excluir junto</button>
      </div>
    </Modal>}
  </div>
}

/** Desenha o render a partir da cena congelada do pedido (não da cena atual), num palco fora da tela. */
async function renderizar(job: any): Promise<Blob> {
  const host = document.createElement('div')
  const w = Math.min(job.largura, 1600), h = Math.round(w * job.altura / job.largura)
  host.style.cssText = `position:fixed;left:-10000px;top:0;width:${w}px;height:${h}px`
  document.body.appendChild(host)
  const e = new EditorCena(host)
  try {
    e.obterModelo = baixarModelo; e.obterArquivoCatalogo = baixarArquivoCatalogo; e.editavel = false; e.somenteNavegar = true
    e.montar(job.cena); e.usarCamera(job.camera)
    await new Promise(ok => setTimeout(ok, 2500))  // modelos 3D reais terminam de carregar
    const url = e.imagem(job.largura, job.altura)
    return await (await fetch(url)).blob()
  } finally { e.destruir(); host.remove() }
}

function PedirRender({ aoFechar, aoPedir }: { aoFechar: () => void; aoPedir: (nome: string, largura: number, altura: number) => void }) {
  const [nome, setNome] = useState('Vista')
  const [res, setRes] = useState('1920x1080')
  return <Modal titulo="Render desta vista" onFechar={aoFechar} estreito>
    <p className="muted">A cena é congelada agora: pode continuar editando que o render sai como está neste momento. A imagem vai para os arquivos do projeto.</p>
    <div className="form">
      <label className="span4">Nome<input value={nome} maxLength={120} onChange={e => setNome(e.target.value)} autoFocus /></label>
      <label className="span4">Tamanho<select value={res} onChange={e => setRes(e.target.value)}>
        <option value="1280x720">HD (1280 × 720)</option><option value="1920x1080">Full HD (1920 × 1080)</option><option value="3840x2160">4K (3840 × 2160)</option><option value="2400x1800">Prancha 4:3 (2400 × 1800)</option></select></label>
    </div>
    <div className="botoes"><button onClick={aoFechar}>Cancelar</button>
      <button className="primario" disabled={!nome.trim()} onClick={() => { const [l, a] = res.split('x').map(Number); aoPedir(nome.trim(), l, a) }}>Renderizar</button></div>
  </Modal>
}

function NovoAmbiente({ aoFechar, aoCriar, proximoX }: { aoFechar: () => void; aoCriar: (d: any) => void; proximoX: number }) {
  const [d, setD] = useState({ nome: '', largura: '4000', profundidade: '3000', pe_direito: '2700' })
  const ok = d.nome.trim().length >= 1 && num(d.largura) >= 500 && num(d.profundidade) >= 500 && num(d.pe_direito) >= 2000 && num(d.pe_direito) <= 8000
  return <Modal titulo="Novo ambiente" onFechar={aoFechar} estreito>
    <p className="muted">Começa retangular; depois é só arrastar as paredes. Medidas em milímetros.</p>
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

function InserirObjeto({ selecionado, aoFechar, aoEscolher }: { selecionado: No | null; aoFechar: () => void; aoEscolher: (o: any, dentro?: { pai: No; socket: string; sk: any }) => void }) {
  const [catalogo, setCatalogo] = useState<any[]>([])
  const [empresa, setEmpresa] = useState<any[]>([])
  const [busca, setBusca] = useState('')
  const [dentro, setDentro] = useState('')
  useEffect(() => {
    api<any[]>('/ambientes3d/produtos').then(setCatalogo).catch(() => setCatalogo([]))
    api<any[]>(`${S}/catalogo`).then(l => setEmpresa(l.filter(x => x.publicada && !x.chave.startsWith('generico-')))).catch(() => setEmpresa([]))
  }, [])
  const sockets = Object.entries<any>(selecionado?.definicao?.sockets ?? {})
  const sk = dentro ? sockets.find(([k]) => k === dentro) : null
  const t = busca.trim().toLowerCase()
  return <Modal titulo="Inserir objeto" onFechar={aoFechar}>
    <div className="filtros">
      <label>Buscar<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Ex.: geladeira, vaso, pendente" autoFocus /></label>
      {sockets.length > 0 && <label>Onde<select value={dentro} onChange={e => setDentro(e.target.value)}>
        <option value="">No ambiente</option>{sockets.map(([k, s]) => <option key={k} value={k}>Dentro de {selecionado!.nome} › {k.replace(/-/g, ' ')} (aceita {s.aceita.join(', ')})</option>)}</select></label>}
    </div>
    {FAMILIAS.map(([fam, itens]) => {
      const vis = itens.filter(([k, nome]) => !t || nome.toLowerCase().includes(t) || k.toLowerCase().includes(t))
      return vis.length ? <section key={fam}><h4>{fam}</h4>
        <div className="stu-cards">{vis.map(([k, nome, dim]) => <button key={k} className="card" onClick={() => aoEscolher({ nome, modelo: `generico:${k}`, dimensoes_mm: dim },
          sk ? { pai: selecionado!, socket: sk[0], sk: sk[1] } : undefined)}>
          <b>{nome}</b><span className="muted">{dim.map(v => fmt(v, 0)).join(' × ')} mm</span></button>)}</div></section> : null
    })}
    {empresa.filter(x => !t || x.nome.toLowerCase().includes(t) || x.categoria.toLowerCase().includes(t)).length > 0 && <section><h4>Catálogo da empresa</h4>
      <div className="stu-cards">{empresa.filter(x => !t || x.nome.toLowerCase().includes(t) || x.categoria.toLowerCase().includes(t)).map(x =>
        <button key={x.id} className="card" onClick={() => aoEscolher({ nome: x.nome, modelo: x.publicada.modelo_ref, dimensoes_mm: x.publicada.dimensoes_mm },
          sk ? { pai: selecionado!, socket: sk[0], sk: sk[1] } : undefined)}>
          <b>{x.nome}</b><span className="muted">{x.categoria} · v{x.publicada.versao} · {x.publicada.dimensoes_mm.map((v: number) => fmt(v, 0)).join(' × ')} mm</span></button>)}</div></section>}
    <h4>Produtos com ficha 3D</h4>
    <div className="stu-cards">{catalogo.filter(p => !t || p.nome.toLowerCase().includes(t)).map(p => <button key={p.produto_id} className="card" onClick={() => aoEscolher({ nome: p.nome, produto_id: p.produto_id,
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
    <p className="muted">Faz uma cópia em milímetros: planta, pé-direito, portas, janelas, materiais e móveis. O original não muda.</p>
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
