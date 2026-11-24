// claude-2 — Ambientes 3D (gêmeo digital, fase de testes): lista de ambientes e editor (3D, planta, calibração com
// medidas de trena, materiais, produtos colocados e orçamento preliminar). A cena é montada em ambientes3d_cena.ts.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, brl, dataBR, getColigada, getFilial, getToken } from '../api'
import Modal from '../components/Modal'
import { Visualizador, Vitrine, lerGlb, PISOS, normalInterna, comprimento, type Planta, type Item, type Materiais } from './ambientes3d_cena'

const A = '/ambientes3d'

/** Baixa um arquivo da API com a credencial do usuário (captura, modelos 3D), avisando o progresso em bytes. */
async function baixarArquivo(caminho: string, progresso?: (recebido: number, total: number) => void, vivo: () => boolean = () => true) {
  const h: Record<string, string> = { Authorization: `Bearer ${getToken()}` }
  const col = getColigada(), fil = getFilial()
  if (col) h['X-Coligada-Id'] = col
  if (fil) h['X-Filial-Id'] = fil
  const r = await fetch(`/api${caminho}`, { headers: h })
  if (!r.ok || !r.body) throw new Error('Não foi possível baixar o arquivo')
  const total = Number(r.headers.get('content-length')) || 0
  const leitor = r.body.getReader(), partes: Uint8Array[] = []
  let recebido = 0
  for (;;) {
    const { done, value } = await leitor.read()
    if (done || !vivo()) break
    partes.push(value); recebido += value.length
    progresso?.(recebido, total)
  }
  const bytes = new Uint8Array(recebido)
  let o = 0
  for (const p of partes) { bytes.set(p, o); o += p.length }
  return bytes.buffer
}
const NIVEL: Record<string, [string, string]> = {
  VISUAL: ['Visual', 'Só para apresentação: as medidas vieram da captura'],
  CALIBRADO: ['Calibrado', 'Medidas de trena confirmadas: serve para orçamento preliminar'],
  TECNICO: ['Técnico validado', 'Medição da engenharia: serve para produção'],
}
const CORES = ['#EEE9E0', '#F5F2EC', '#E3DCCF', '#CFC6B6', '#B9B2A3', '#7C7562', '#5E6B5C', '#3E3D3A']
const m2 = (n: number) => n.toFixed(2).replace('.', ',')

type Detalhe = { id: number; nome: string; tipo: string; nivel_medida: string; versao: number; ficticio: boolean; planta: Planta
  materiais: Materiais; medidas_informadas: any; paredes: { parede: number; comprimento: number }[]; area: number; perimetro: number
  itens: (Item & { produto_id: number; codigo: string; acabamento: string | null; preco: number; quantidade: number })[]
  alertas: { tipo: string; itens: number[]; mensagem: string }[]
  studio?: null | { projeto_id: number; codigo: string; projeto: string; revisao: number; status: string; editavel: boolean }
  captura: null | { id: number; formato?: 'ply' | 'spz'; tamanho_mb: number; origem: string; criado_em: string; relatorio: any
    alinhamento: { escala: number; rotacao: number[]; posicao: number[] } } }

// ---- lista ------------------------------------------------------------------------------------------------------

export default function Ambientes3D() {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [novo, setNovo] = useState<{ nome: string; tipo: string } | null>(null)
  const navegar = useNavigate()
  const carregar = useCallback(() => { api<any[]>(A).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar() }, [carregar])
  const exemplo = async () => { try { const a = await api(`${A}/exemplo`, { method: 'POST' }); navegar(`/comercial/ambientes/${a.id}`) } catch (e: any) { setErro(e.message) } }
  const criar = async () => { try { const a = await api(A, { body: novo }); navegar(`/comercial/ambientes/${a.id}`) } catch (e: any) { setErro(e.message) } }
  return <>
    <div className="topo"><h1>Ambientes 3D <span className="status EM_APROVACAO">fase de testes</span></h1>
      <div className="botoes"><button onClick={exemplo}>Criar ambiente de exemplo</button>
        <button className="primario" onClick={() => setNovo({ nome: '', tipo: 'SALA' })}>Novo ambiente</button></div></div>
    <p className="muted">O ambiente é desenhado a partir da planta (paredes, portas, janelas e pé-direito), recebe as medidas de trena para calibrar e os produtos do catálogo para montar a proposta. As capturas reais (vídeo, fotos, scans) entram nas próximas etapas.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Ambiente</th><th>Tipo</th><th>Nível de medida</th><th>Versão</th><th>Atualizado</th></tr></thead><tbody>
      {lista.map(a => <tr key={a.id}><td><Link to={`/comercial/ambientes/${a.id}`}>{a.nome}</Link>{a.ficticio && <span className="muted"> · fictício</span>}</td>
        <td>{a.tipo}</td><td>{NIVEL[a.nivel_medida]?.[0] ?? a.nivel_medida}</td><td>{a.versao}</td><td>{dataBR(a.atualizado_em)}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum ambiente ainda. Comece pelo ambiente de exemplo.</div>}</div>
    {novo && <Modal titulo="Novo ambiente" onFechar={() => setNovo(null)} estreito>
      <p className="muted">Começa como uma sala de 4,00 x 3,00 m com uma porta; depois ajuste a planta e calibre com a trena.</p>
      <div className="form"><label className="span4">Nome<input value={novo.nome} onChange={e => setNovo({ ...novo, nome: e.target.value })} placeholder="Ex.: Living — cliente Silva" /></label>
        <label className="span4">Tipo<select value={novo.tipo} onChange={e => setNovo({ ...novo, tipo: e.target.value })}>
          {['SALA', 'COZINHA', 'QUARTO', 'BANHEIRO', 'ESCRITORIO', 'SHOWROOM', 'OUTRO'].map(t => <option key={t}>{t}</option>)}</select></label></div>
      <div className="botoes"><button onClick={() => setNovo(null)}>Voltar</button><button className="primario" disabled={novo.nome.trim().length < 3} onClick={criar}>Criar</button></div>
    </Modal>}
  </>
}

// ---- planta 2D (vista de cima, com medidas; arrastar move o móvel) ----------------------------------------------

function cantos(it: Item): [number, number][] {
  const t = (it.rotacao * Math.PI) / 180, c = Math.cos(t), s = Math.sin(t)
  return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => {
    const dx = (a * it.largura) / 2, dy = (b * it.profundidade) / 2
    return [it.x + dx * c - dy * s, it.y + dx * s + dy * c] as [number, number]
  })
}

function PlantaSVG({ planta, itens, alertas, selecionado, aoSelecionar, aoMover }: { planta: Planta; itens: Item[]; alertas: Detalhe['alertas']
  selecionado: number | null; aoSelecionar: (id: number | null) => void; aoMover: (id: number, x: number, y: number) => void }) {
  const v = planta.vertices
  const xs = v.map(p => p[0]), ys = v.map(p => p[1])
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  const W = 440, mg = 58, esc = (W - 2 * mg) / Math.max(x1 - x0, y1 - y0, 1)
  const H = (y1 - y0) * esc + 2 * mg
  const X = (x: number) => mg + (x - x0) * esc, Y = (y: number) => mg + (y - y0) * esc
  const svg = useRef<SVGSVGElement>(null)
  const [arrasto, setArrasto] = useState<{ id: number; dx: number; dy: number; x: number; y: number } | null>(null)
  const comAlerta = new Set(alertas.flatMap(a => a.itens))
  const ponto = (e: React.PointerEvent) => {
    const r = svg.current!.getBoundingClientRect(), k = W / r.width
    return [x0 + ((e.clientX - r.left) * k - mg) / esc, y0 + ((e.clientY - r.top) * k - mg) / esc]
  }
  const snap = (n: number) => Math.round(n * 100) / 100  // 1 cm
  return <svg ref={svg} viewBox={`0 0 ${W} ${H}`} className="amb-planta" role="img" aria-label="Planta do ambiente"
    onPointerMove={e => { if (!arrasto) return; const [px, py] = ponto(e); setArrasto({ ...arrasto, x: snap(px - arrasto.dx), y: snap(py - arrasto.dy) }) }}
    onPointerUp={() => { if (arrasto) { aoMover(arrasto.id, arrasto.x, arrasto.y); setArrasto(null) } }}
    onPointerDown={e => { if ((e.target as Element).tagName === 'svg') aoSelecionar(null) }}>
    <polygon points={v.map(p => `${X(p[0])},${Y(p[1])}`).join(' ')} className="amb-piso" />
    {itens.filter(i => i.forma === 'TAPETE').concat(itens.filter(i => i.forma !== 'TAPETE')).map(it0 => {
      const it = arrasto?.id === it0.id ? { ...it0, x: arrasto.x, y: arrasto.y } : it0
      return <g key={it.id} className={`amb-item${it.id === selecionado ? ' sel' : ''}${comAlerta.has(it.id) ? ' alerta' : ''}${it.forma === 'TAPETE' ? ' tapete' : ''}`}
        onPointerDown={e => { e.stopPropagation(); (e.target as Element).setPointerCapture?.(e.pointerId); aoSelecionar(it.id); const [px, py] = ponto(e); setArrasto({ id: it.id, dx: px - it.x, dy: py - it.y, x: it.x, y: it.y }) }}>
        <polygon points={cantos(it).map(p => `${X(p[0])},${Y(p[1])}`).join(' ')} style={{ fill: it.cor }} />
        <text x={X(it.x)} y={Y(it.y) + 4} textAnchor="middle">{it.nome.split(' ')[0]}</text>
      </g>
    })}
    {v.map((a, i) => {
      const b = v[(i + 1) % v.length], L = comprimento(a, b), [nx, ny] = normalInterna(v, i)
      const mx = (a[0] + b[0]) / 2 - nx * 0.32, my = (a[1] + b[1]) / 2 - ny * 0.32
      return <g key={i}><line x1={X(a[0])} y1={Y(a[1])} x2={X(b[0])} y2={Y(b[1])} className="amb-parede" />
        <text x={X(mx)} y={Y(my) + 4} textAnchor="middle" className="amb-cota"><tspan className="amb-num">P{i + 1} · </tspan>{m2(L)} m</text></g>
    })}
    {planta.aberturas.map(o => {
      const a = v[o.parede], b = v[(o.parede + 1) % v.length], L = comprimento(a, b), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L
      const [nx, ny] = normalInterna(v, o.parede)
      const p0 = [a[0] + ux * o.inicio, a[1] + uy * o.inicio], p1 = [p0[0] + ux * o.largura, p0[1] + uy * o.largura]
      const folha = [p0[0] + nx * o.largura, p0[1] + ny * o.largura]
      return <g key={o.id}><line x1={X(p0[0])} y1={Y(p0[1])} x2={X(p1[0])} y2={Y(p1[1])} className="amb-vao" />
        {o.tipo === 'PORTA'
          ? <><line x1={X(p0[0])} y1={Y(p0[1])} x2={X(folha[0])} y2={Y(folha[1])} className="amb-folha" />
            <path d={`M${X(folha[0])} ${Y(folha[1])} A ${o.largura * esc} ${o.largura * esc} 0 0 ${nx * uy - ny * ux > 0 ? 1 : 0} ${X(p1[0])} ${Y(p1[1])}`} className="amb-giro" /></>
          : <line x1={X(p0[0])} y1={Y(p0[1])} x2={X(p1[0])} y2={Y(p1[1])} className="amb-janela" />}
      </g>
    })}
  </svg>
}

// ---- editor -----------------------------------------------------------------------------------------------------

export function EditorAmbiente() {
  const { id } = useParams()
  const [amb, setAmb] = useState<Detalhe | null>(null)
  const [catalogo, setCatalogo] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [aba, setAba] = useState<'planta' | 'calibrar' | 'materiais' | 'produtos' | 'orcamento' | 'captura'>('planta')
  const [camadas, setCamadas] = useState({ captura: true, arq: true, movel: true })
  const [carga, setCarga] = useState<string>('')
  const [sel, setSel] = useState<number | null>(null)
  const [modo, setModo] = useState<'ORBITA' | 'CAMINHAR'>('ORBITA')
  const [vitrine, setVitrine] = useState<any | null>(null)
  const [recorte, setRecorte] = useState(true)
  const host = useRef<HTMLDivElement>(null)
  const viz = useRef<Visualizador | null>(null)
  const primeira = useRef(true)

  const carregar = useCallback(() => { api<Detalhe>(`${A}/${id}`).then(d => { setAmb(d); setErro('') }).catch(e => setErro(e.message)) }, [id])
  useEffect(() => { carregar(); api<any[]>(`${A}/produtos`).then(setCatalogo).catch(() => undefined) }, [carregar])

  // o palco só existe depois que o ambiente carrega: o visualizador nasce aí e morre ao sair da tela
  useEffect(() => () => { viz.current?.destruir(); viz.current = null }, [])
  useEffect(() => {
    if (!amb || !host.current) return
    if (!viz.current) {
      const v = new Visualizador(host.current); viz.current = v
      v.aoSelecionar = idSel => setSel(idSel)
      v.obterModelo = pid => baixarArquivo(`${A}/produtos/${pid}/modelo.glb`)
      new ResizeObserver(() => v.ajustar()).observe(host.current)
    }
    viz.current.montar(amb.planta, amb.materiais, amb.itens, sel)
    if (primeira.current) { viz.current.enquadrar(); primeira.current = false }
  }, [amb])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { viz.current?.selecionar(sel) }, [sel])
  // reconstrução fotográfica: baixada com a credencial do usuário e entregue ao visualizador como arquivo local
  const capturaId = amb?.captura?.id
  useEffect(() => {
    if (!capturaId || !viz.current) return
    let vivo = true
    setCarga('Baixando a captura…')
    const cap = amb!.captura!
    baixarArquivo(`${A}/${id}/captura/arquivo`,
      (recebido, total) => setCarga(`Baixando a captura… ${(recebido / 1e6).toFixed(0)}${total ? ` de ${(total / 1e6).toFixed(0)}` : ''} MB`),
      () => vivo)
      .then(b => { if (!vivo) return; setCarga('Montando a captura…'); return viz.current?.carregarCaptura(b, cap.formato ?? 'ply', `${cap.id}`, cap.alinhamento) })
      .then(() => { if (vivo) setCarga('') })
      .catch(e => { if (vivo) setCarga(e.message) })
    return () => { vivo = false }
  }, [capturaId])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (viz.current && amb?.captura) viz.current.alinhar(amb.captura.alinhamento) }, [amb?.captura?.alinhamento])  // eslint-disable-line react-hooks/exhaustive-deps
  const trocarCamada = (k: 'captura' | 'arq' | 'movel') => { const c = { ...camadas, [k]: !camadas[k] }; setCamadas(c); if (viz.current) { viz.current.camadas = c; viz.current.aplicarCamadas() } }

  const chamar = async (fn: () => Promise<any>) => { try { const d = await fn(); if (d?.id) setAmb(d); setErro('') } catch (e: any) { setErro(e.message) } }
  const item = amb?.itens.find(i => i.id === sel) ?? null
  const salvarItem = (it: any, mudanca: any) => chamar(() => api(`${A}/${id}/itens/${it.id}`, { method: 'PUT', body: {
    produto_id: it.produto_id, x: it.x, y: it.y, rotacao: it.rotacao, acabamento: it.acabamento, cor: it.cor, quantidade: it.quantidade, ...mudanca } }))
  const trocarModo = (m: 'ORBITA' | 'CAMINHAR') => { setModo(m); viz.current?.definirModo(m) }
  const recarregarCatalogo = () => api<any[]>(`${A}/produtos`).then(setCatalogo)
  const enviarModelo = async (pid: number, f: File) => {
    try {
      const fd = new FormData(); fd.append('arquivo', f); fd.append('origem', `Envio manual · ${f.name}`.slice(0, 200))
      await api(`${A}/produtos/${pid}/modelo`, { form: fd })
      await recarregarCatalogo(); carregar(); setErro('')
    } catch (e: any) { setErro(e.message) }
  }
  const removerModelo = async (pid: number) => {
    try { await api(`${A}/produtos/${pid}/modelo`, { method: 'DELETE' }); setVitrine(null); await recarregarCatalogo(); carregar() } catch (e: any) { setErro(e.message) }
  }

  if (!amb) return <>{erro ? <div className="erro">{erro}</div> : <p className="muted">Carregando…</p>}</>
  return <>
    <div className="topo"><h1><Link to="/comercial/ambientes" className="muted">Ambientes 3D</Link> › {amb.nome}</h1>
      <div className="botoes"><button className={modo === 'ORBITA' ? 'primario' : ''} onClick={() => trocarModo('ORBITA')}>Ver de fora</button>
        <button className={modo === 'CAMINHAR' ? 'primario' : ''} onClick={() => trocarModo('CAMINHAR')}>Caminhar</button>
        <button onClick={() => { const a = document.createElement('a'); a.href = viz.current!.imagem(); a.download = `${amb.nome}.jpg`; a.click() }}>Salvar imagem</button></div></div>
    <p className="muted"><span className={`status ${amb.nivel_medida === 'VISUAL' ? 'EM_APROVACAO' : 'APROVADO'}`}>{NIVEL[amb.nivel_medida]?.[0]}</span> {NIVEL[amb.nivel_medida]?.[1]} · versão {amb.versao} · {m2(amb.area)} m² · pé-direito {m2(amb.planta.pe_direito)} m{amb.ficticio && ' · ambiente fictício'}</p>
    {amb.studio && <div className={amb.studio.editavel ? 'info' : 'aviso'}>Faz parte do projeto <Link to={`/studio/projetos/${amb.studio.projeto_id}`}>{amb.studio.codigo} · {amb.studio.projeto}</Link>, revisão {amb.studio.revisao}{amb.studio.editavel ? ' (rascunho): as alterações entram no histórico da revisão.' : ' — revisão em análise ou aprovada: só leitura. Para mudar, peça uma nova revisão no projeto.'}</div>}
    {erro && <div className="erro">{erro}</div>}
    <div className="amb-layout">
      <div className="amb-palco">
        <div ref={host} className="amb-canvas" />
        <div className="amb-camadas">
          {amb.captura && <label><input type="checkbox" checked={camadas.captura} onChange={() => trocarCamada('captura')} /> Captura real</label>}
          {amb.captura && camadas.captura && <label title="Esconde o que a captura tem fora das paredes e acima do teto (o lado de fora, o fundo e manchas soltas)">
            <input type="checkbox" checked={recorte} onChange={() => { const r = !recorte; setRecorte(r); if (viz.current) { viz.current.recorte = r; viz.current.agendarRecorte() } }} /> Só dentro do ambiente</label>}
          <label><input type="checkbox" checked={camadas.arq} onChange={() => trocarCamada('arq')} /> Paredes e piso</label>
          <label><input type="checkbox" checked={camadas.movel} onChange={() => trocarCamada('movel')} /> Móveis</label>
          {carga && <span className="muted">{carga}</span>}
        </div>
        {modo === 'CAMINHAR' && <div className="amb-direcional">
          {([['▲', 1, 0], ['◀', 0, -1], ['▶', 0, 1], ['▼', -1, 0]] as const).map(([r, f, g]) =>
            <button key={r} aria-label={r} onPointerDown={() => { const t = setInterval(() => f ? viz.current?.andar(f, 0, 1 / 30) : viz.current?.girar(g * 0.05), 33); const parar = () => { clearInterval(t); window.removeEventListener('pointerup', parar) }; window.addEventListener('pointerup', parar) }}>{r}</button>)}
          <span className="muted">teclado: W A S D e setas · arraste para olhar</span></div>}
        {amb.alertas.length > 0 && <div className="amb-alertas">{amb.alertas.map((a, k) => <div key={k} className="erro" onClick={() => setSel(a.itens[0])}>{a.mensagem}</div>)}</div>}
      </div>
      <div className="amb-painel">
        <div className="abas">{([['planta', 'Planta'], ['calibrar', 'Calibrar'], ['materiais', 'Materiais'], ['produtos', 'Produtos'], ['orcamento', 'Orçamento'], ['captura', 'Captura']] as const).map(([k, r]) =>
          <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}</div>
        {aba === 'planta' && <>
          <PlantaSVG planta={amb.planta} itens={amb.itens} alertas={amb.alertas} selecionado={sel} aoSelecionar={setSel}
            aoMover={(idm, x, y) => { const it = amb.itens.find(i => i.id === idm); if (it && (it.x !== x || it.y !== y)) salvarItem(it, { x, y }) }} />
          <p className="muted">Arraste os móveis na planta. Paredes numeradas (P1, P2…) como no assistente de calibração.</p>
        </>}
        {aba === 'calibrar' && <Calibrar amb={amb} aoAplicar={d => setAmb(d)} />}
        {aba === 'materiais' && <MateriaisPainel amb={amb} aoSalvar={mat => chamar(() => api(`${A}/${id}/materiais`, { method: 'PUT', body: { materiais: mat } }))} />}
        {aba === 'produtos' && <div className="amb-catalogo">
          {vitrine && <Vitrine360 produto={vitrine} aoFechar={() => setVitrine(null)} />}
          {catalogo.map(p => <div key={p.produto_id} className="card">
          <b>{p.nome}</b><div className="muted">{m2(p.largura)} x {m2(p.profundidade)} x {m2(p.altura)} m · {brl(p.preco)}</div>
          <div className="muted">{p.modelo ? `Modelo 3D real · ${p.modelo_mb} MB · ${p.modelo_origem}` : 'Sem modelo 3D: desenhado pela forma'}</div>
          <div className="botoes">
            <button className="pequeno" onClick={() => { const c = amb.planta.vertices.reduce((s, q) => [s[0] + q[0] / amb.planta.vertices.length, s[1] + q[1] / amb.planta.vertices.length], [0, 0])
              chamar(() => api(`${A}/${id}/itens`, { body: { produto_id: p.produto_id, x: +c[0].toFixed(2), y: +c[1].toFixed(2), rotacao: 0, acabamento: p.acabamentos?.[0]?.nome ?? null, cor: p.acabamentos?.[0]?.cor ?? p.cor } }))
            }}>Colocar no ambiente</button>
            {p.modelo && <button className="pequeno" onClick={() => setVitrine(p)}>Ver em 360°</button>}
            <label className="botao pequeno">{p.modelo ? 'Trocar modelo 3D' : 'Enviar modelo 3D (.glb)'}<input type="file" accept=".glb" hidden
              onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) enviarModelo(p.produto_id, f) }} /></label>
            {p.modelo && <button className="pequeno perigo" onClick={() => removerModelo(p.produto_id)}>Remover modelo</button>}
          </div></div>)}
          {!catalogo.length && <div className="vazio">Nenhum produto com ficha 3D ainda.</div>}</div>}
        {aba === 'orcamento' && <Orcamento id={amb.id} versao={amb.versao + amb.itens.length} />}
        {aba === 'captura' && <CapturaPainel amb={amb} aoMudar={d => setAmb(d)} />}
        {item && <ItemSelecionado item={item} catalogo={catalogo} aoMudar={m => salvarItem(item, m)}
          aoRemover={() => { chamar(() => api(`${A}/${id}/itens/${item.id}`, { method: 'DELETE' })); setSel(null) }} />}
      </div>
    </div>
  </>
}

/** O produto sozinho, em 360°: gira devagar, arrastar gira à mão. Mostra o modelo real nas medidas da ficha. */
function Vitrine360({ produto, aoFechar }: { produto: any; aoFechar: () => void }) {
  const host = useRef<HTMLDivElement>(null)
  const [estado, setEstado] = useState('Baixando o modelo…')
  useEffect(() => {
    if (!host.current) return
    const v = new Vitrine(host.current), obs = new ResizeObserver(() => v.ajustar())
    obs.observe(host.current)
    let vivo = true
    baixarArquivo(`${A}/produtos/${produto.produto_id}/modelo.glb`).then(lerGlb)
      .then(cena => { if (vivo) { v.mostrar(cena, produto.largura, produto.altura, produto.profundidade); setEstado('') } })
      .catch(e => { if (vivo) setEstado(e.message) })
    return () => { vivo = false; obs.disconnect(); v.destruir() }
  }, [produto.produto_id, produto.modelo])  // eslint-disable-line react-hooks/exhaustive-deps
  return <div className="card amb-vitrine">
    <div className="amb-vitrine-topo"><b>{produto.nome}</b><button className="pequeno" onClick={aoFechar}>Fechar</button></div>
    <div ref={host} className="amb-vitrine-palco" />
    <div className="muted">{estado || `${m2(produto.largura)} x ${m2(produto.profundidade)} x ${m2(produto.altura)} m · arraste para girar, role para aproximar`}</div>
  </div>
}

function ItemSelecionado({ item, catalogo, aoMudar, aoRemover }: { item: any; catalogo: any[]; aoMudar: (m: any) => void; aoRemover: () => void }) {
  const p = catalogo.find(c => c.produto_id === item.produto_id)
  const mover = (dx: number, dy: number) => aoMudar({ x: +(item.x + dx).toFixed(3), y: +(item.y + dy).toFixed(3) })
  return <div className="card amb-sel">
    <b>{item.nome}</b><div className="muted">x {m2(item.x)} m · y {m2(item.y)} m · giro {item.rotacao}°</div>
    {p?.acabamentos?.length > 0 && <label>Acabamento<select value={item.acabamento ?? ''} onChange={e => { const a = p.acabamentos.find((x: any) => x.nome === e.target.value); aoMudar({ acabamento: a?.nome, cor: a?.cor }) }}>
      {p.acabamentos.map((a: any) => <option key={a.nome}>{a.nome}</option>)}</select></label>}
    <div className="botoes">
      <button className="pequeno" onClick={() => mover(0, -0.05)}>↑</button><button className="pequeno" onClick={() => mover(0, 0.05)}>↓</button>
      <button className="pequeno" onClick={() => mover(-0.05, 0)}>←</button><button className="pequeno" onClick={() => mover(0.05, 0)}>→</button>
      <button className="pequeno" onClick={() => aoMudar({ rotacao: (item.rotacao + 345) % 360 })}>⟲ 15°</button>
      <button className="pequeno" onClick={() => aoMudar({ rotacao: (item.rotacao + 90) % 360 })}>⟳ 90°</button>
      <button className="pequeno perigo" onClick={aoRemover}>Remover</button></div>
  </div>
}

function MateriaisPainel({ amb, aoSalvar }: { amb: Detalhe; aoSalvar: (m: any) => void }) {
  const [parede, setParede] = useState('todas')
  const mat = amb.materiais
  const corParede = (cor: string) => parede === 'todas' ? aoSalvar({ ...mat, paredes: cor, paredes_cor: {} })
    : aoSalvar({ ...mat, paredes_cor: { ...(mat.paredes_cor || {}), [parede]: cor } })
  return <div>
    <h3>Piso</h3>
    <div className="amb-amostras">{Object.entries(PISOS).map(([k, p]) => <button key={k} className={mat.piso === k ? 'sel' : ''} onClick={() => aoSalvar({ ...mat, piso: k })}>
      <span style={{ background: p.amostra }} />{p.nome}</button>)}</div>
    <h3>Paredes</h3>
    <label>Aplicar em<select value={parede} onChange={e => setParede(e.target.value)}><option value="todas">Todas as paredes</option>
      {amb.paredes.map(p => <option key={p.parede} value={String(p.parede)}>Parede P{p.parede + 1} ({m2(p.comprimento)} m)</option>)}</select></label>
    <div className="amb-cores">{CORES.map(c => <button key={c} aria-label={c} style={{ background: c }} onClick={() => corParede(c)} />)}
      <input type="color" aria-label="Outra cor" onChange={e => corParede(e.target.value)} /></div>
  </div>
}

function Orcamento({ id, versao }: { id: number; versao: number }) {
  const [o, setO] = useState<any>(null)
  useEffect(() => { api(`${A}/${id}/orcamento`).then(setO).catch(() => undefined) }, [id, versao])
  if (!o) return null
  return <div>
    {o.aviso && <p className="muted">{o.aviso}</p>}
    <div className="tabela"><table><thead><tr><th>Produto</th><th>Acabamento</th><th className="num">Qtd.</th><th className="num">Total</th></tr></thead><tbody>
      {o.itens.map((i: any) => <tr key={`${i.produto_id}-${i.acabamento}`}><td>{i.nome}</td><td>{i.acabamento}</td><td className="num">{i.quantidade}</td><td className="num">{brl(i.total)}</td></tr>)}
      <tr><td colSpan={3}><b>Total</b></td><td className="num"><b>{brl(o.total)}</b></td></tr></tbody></table></div>
  </div>
}

function Calibrar({ amb, aoAplicar }: { amb: Detalhe; aoAplicar: (d: Detalhe) => void }) {
  const ant = amb.medidas_informadas
  const [paredes, setParedes] = useState<Record<number, string>>(() => Object.fromEntries(amb.paredes.map(p => [p.parede, ant?.paredes?.[String(p.parede)] != null ? String(ant.paredes[String(p.parede)]) : ''])))
  const [pe, setPe] = useState(ant?.pe_direito ? String(ant.pe_direito) : '')
  const [abs, setAbs] = useState<Record<string, Record<string, string>>>({})
  const [esquadro, setEsquadro] = useState(true)
  const [previa, setPrevia] = useState<any>(null)
  const [erro, setErro] = useState('')
  const num = (s: string) => { const n = parseFloat((s || '').replace(',', '.')); return isFinite(n) && n > 0 ? n : null }
  const corpo = useMemo(() => ({
    paredes: Object.fromEntries(Object.entries(paredes).filter(([, s]) => num(s)).map(([k, s]) => [k, num(s)])),
    pe_direito: num(pe), esquadro,
    aberturas: Object.fromEntries(Object.entries(abs).map(([k, m]) => [k, Object.fromEntries(Object.entries(m).filter(([, s]) => num(s) != null || s === '0').map(([c, s]) => [c, s === '0' ? 0 : num(s)]))])),
  }), [paredes, pe, abs, esquadro])
  const enviar = async (aplicar: boolean) => {
    try {
      const r = await api(`${A}/${amb.id}/calibrar`, { body: { ...corpo, aplicar } })
      setErro(''); setPrevia(r); if (aplicar && r.ambiente) aoAplicar(r.ambiente)
    } catch (e: any) { setErro(e.message) }
  }
  return <div>
    <p className="muted">Meça com a trena e informe em metros. As paredes seguem a numeração da planta (P1, P2…). Portas e janelas mantêm o próprio tamanho; só a posição acompanha a parede.</p>
    <div className="tabela"><table><thead><tr><th>Elemento</th><th className="num">Detectado</th><th>Medida real (m)</th></tr></thead><tbody>
      {amb.paredes.map(p => <tr key={p.parede}><td>Parede P{p.parede + 1}</td><td className="num">{m2(p.comprimento)}</td>
        <td><input inputMode="decimal" value={paredes[p.parede] ?? ''} onChange={e => setParedes({ ...paredes, [p.parede]: e.target.value })} placeholder={m2(p.comprimento)} /></td></tr>)}
      <tr><td>Pé-direito</td><td className="num">{m2(amb.planta.pe_direito)}</td><td><input inputMode="decimal" value={pe} onChange={e => setPe(e.target.value)} placeholder={m2(amb.planta.pe_direito)} /></td></tr>
      {amb.planta.aberturas.flatMap(o => (['largura', 'altura', ...(o.tipo === 'JANELA' ? ['peitoril'] : []), 'inicio'] as const).map(c =>
        <tr key={`${o.id}-${c}`}><td>{o.tipo === 'PORTA' ? 'Porta' : 'Janela'} ({o.id}) — {c === 'inicio' ? 'distância do canto' : c}</td><td className="num">{m2((o as any)[c])}</td>
          <td><input inputMode="decimal" value={abs[o.id]?.[c] ?? ''} placeholder={m2((o as any)[c])} onChange={e => setAbs({ ...abs, [o.id]: { ...(abs[o.id] || {}), [c]: e.target.value } })} /></td></tr>))}
    </tbody></table></div>
    <label className="facial-aceite"><input type="checkbox" checked={esquadro} onChange={e => setEsquadro(e.target.checked)} /> Cantos em esquadro (desmarque se alguma parede for torta)</label>
    {erro && <div className="erro">{erro}</div>}
    <div className="botoes"><button onClick={() => enviar(false)}>Pré-visualizar</button><button className="primario" onClick={() => enviar(true)}>Aplicar calibração</button></div>
    {previa && <>
      {previa.alertas?.map((a: string, k: number) => <div key={k} className="erro">{a}</div>)}
      <div className="tabela"><table><thead><tr><th>Parede</th><th className="num">Detectado</th><th className="num">Informado</th><th className="num">Resultado</th><th className="num">Desvio</th></tr></thead><tbody>
        {previa.relatorio.map((r: any) => <tr key={r.parede}><td>P{r.parede + 1}</td><td className="num">{m2(r.detectado)}</td><td className="num">{r.informado != null ? m2(r.informado) : '—'}</td>
          <td className="num">{m2(r.resultado)}</td><td className="num">{r.desvio_mm != null ? `${r.desvio_mm} mm` : '—'}</td></tr>)}</tbody></table></div>
      <p className="muted">Nível depois de aplicar: <b>{NIVEL[previa.nivel_resultante]?.[0]}</b>{previa.ambiente && ' — aplicado.'}</p>
    </>}
  </div>
}

function CapturaPainel({ amb, aoMudar }: { amb: Detalhe; aoMudar: (d: Detalhe) => void }) {
  const c = amb.captura
  const [al, setAl] = useState(c?.alinhamento ?? { escala: 1, rotacao: [180, 0, 0], posicao: [0, 0, 0] })
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  useEffect(() => { if (c) setAl(c.alinhamento) }, [c?.id])  // eslint-disable-line react-hooks/exhaustive-deps
  const enviar = async (f: File) => {
    setEnviando(true); setErro('')
    try { const fd = new FormData(); fd.append('arquivo', f); fd.append('origem', 'Envio manual pela tela'); aoMudar(await api(`${A}/${amb.id}/captura`, { form: fd })) }
    catch (e: any) { setErro(e.message) } finally { setEnviando(false) }
  }
  const mudar = (novo: typeof al) => { setAl(novo); aoMudar({ ...amb, captura: { ...c!, alinhamento: novo } }) }
  const salvar = async () => { try { aoMudar(await api(`${A}/${amb.id}/captura/alinhamento`, { method: 'PUT', body: al })) } catch (e: any) { setErro(e.message) } }
  const num = (v: number, d = 2) => Number(Number(v).toFixed(d))
  const q = c?.relatorio?.qualidade ? (Object.values(c.relatorio.qualidade).at(-1) as any) : null
  return <div>
    <p className="muted">A captura real é a reconstrução fotográfica do ambiente (Gaussian Splatting). Ela fica por baixo da planta editável: alinhe-a às paredes e ao piso com os controles abaixo.</p>
    {erro && <div className="erro">{erro}</div>}
    <label className="amb-envio">Enviar reconstrução (.spz ou .ply)<input type="file" accept=".spz,.ply" disabled={enviando} onChange={e => { const f = e.target.files?.[0]; if (f) enviar(f) }} /></label>
    <p className="muted">Prefira o .spz: é cerca de 12 vezes menor que o .ply e abre bem mais rápido no celular.</p>
    {enviando && <p className="muted">Enviando…</p>}
    {c ? <>
      <div className="tabela"><table><tbody>
        <tr><td>Origem</td><td>{c.origem}</td></tr><tr><td>Tamanho</td><td>{c.tamanho_mb} MB ({(c.formato ?? 'ply').toUpperCase()})</td></tr><tr><td>Recebida em</td><td>{dataBR(c.criado_em)}</td></tr>
        {c.relatorio?.registradas != null && <tr><td>Fotos com posição</td><td>{c.relatorio.registradas} de {c.relatorio.imagens}</td></tr>}
        {c.relatorio?.gaussianas != null && <tr><td>Gaussianas</td><td>{Number(c.relatorio.gaussianas).toLocaleString('pt-BR')}</td></tr>}
        {q && <tr><td>Qualidade em fotos fora do treino</td><td>PSNR {num(q.psnr, 1)} · SSIM {num(q.ssim, 3)} · LPIPS {num(q.lpips, 3)}</td></tr>}
      </tbody></table></div>
      <h3>Alinhamento com a planta</h3>
      <div className="form">
        <label className="span4">Escala ({num(al.escala, 3)})<input type="range" min={0.05} max={5} step={0.005} value={al.escala} onChange={e => mudar({ ...al, escala: +e.target.value })} /></label>
        {['X (inclinar frente/trás)', 'Y (girar)', 'Z (inclinar lados)'].map((nome, i) =>
          <label key={nome} className="span4">Rotação {nome}: {num(al.rotacao[i], 1)}°<input type="range" min={-180} max={180} step={0.5} value={al.rotacao[i]}
            onChange={e => { const r = [...al.rotacao]; r[i] = +e.target.value; mudar({ ...al, rotacao: r }) }} /></label>)}
        {['X', 'Y (altura)', 'Z'].map((nome, i) =>
          <label key={nome} className="span4">Posição {nome}: {num(al.posicao[i])} m<input type="range" min={-10} max={10} step={0.01} value={al.posicao[i]}
            onChange={e => { const p = [...al.posicao]; p[i] = +e.target.value; mudar({ ...al, posicao: p }) }} /></label>)}
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar alinhamento</button></div>
    </> : <div className="vazio">Este ambiente ainda não tem captura real.</div>}
  </div>
}
