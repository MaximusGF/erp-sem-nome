// claude-2 — Studio: cena 3D do editor. Dados do projeto em mm com Z para cima; no three.js, metros com Y para cima:
// (x, y, z) mm → (x, z, −y) / 1000, e o quatérnio segue a mesma troca de eixos. Cada nó da árvore vira um Object3D
// aninhado no do pai. Objetos são montados por modelos com componentes nomeados (chave semântica, ex.:
// "porta-esquerda/puxador"); cada malha declara a parte de material (slot). Tudo pode ser selecionado: o objeto com
// um clique; entrando nele (duplo clique), o componente; Esc sobe um nível. As alças movem/giram e, ao soltar,
// avisam a tela com a pose final (um comando por arraste).
import * as THREE from '../vendor/three/three.module.js'
import { OrbitControls } from '../vendor/three/OrbitControls.js'
import { TransformControls } from '../vendor/three/TransformControls.js'
import { GLTFLoader } from '../vendor/three/GLTFLoader.js'

export type No = {
  chave: string; pai: string | null; tipo: string; nome: string; ordem: number
  posicao_mm: number[]; rotacao_q: number[]; dimensoes_mm: number[] | null; modelo: string | null; produto_id: number | null
  propriedades: any; materiais: Record<string, any>; componentes: Record<string, any>; visivel: boolean; bloqueado: boolean
}
export type Selecao = { chave: string; componente?: string; parede?: number } | null
export type Componente = { chave: string; nome: string; filhos: Componente[]; slots: string[] }

// ---- conversões ----------------------------------------------------------------------------------------------------
export const paraCena = (p: number[]) => new THREE.Vector3(p[0] / 1000, p[2] / 1000, -p[1] / 1000)
export const deCena = (v: any) => [v.x * 1000, -v.z * 1000, v.y * 1000]
export const qParaCena = (q: number[]) => new THREE.Quaternion(q[0], q[2], -q[1], q[3])
export const qDeCena = (q: any) => [q.x, -q.z, q.y, q.w]
export function grausDeQ(q: number[]) {  // ângulos (X, Y, Z) em graus no sistema do projeto (Z para cima)
  const e = new THREE.Euler().setFromQuaternion(new THREE.Quaternion(q[0], q[1], q[2], q[3]), 'ZYX')
  return [e.x, e.y, e.z].map(r => THREE.MathUtils.radToDeg(r))
}
export function qDeGraus(g: number[]) {
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(...g.map(THREE.MathUtils.degToRad) as [number, number, number], 'ZYX'))
  return [q.x, q.y, q.z, q.w]
}

// ---- modelos de objetos com componentes -----------------------------------------------------------------------------
export const PADRAO: Record<string, string> = {
  principal: '#B9A68C', tecido: '#CFC4B2', madeira: '#8B6A4A', metal: '#9A9A98', vidro: '#BFD7E0', pedra: '#D9D4CC',
  inox: '#C8CACC', plastico: '#EDEDED', borracha: '#3A3A3A', laca: '#F1EEE8', luz: '#FFF3D6',
  batente: '#E6E0D4', folha: '#F4F1EA', aluminio: '#B9BCBE', pessoa: '#A59C8E',
}
export const ROTULO_SLOT: Record<string, string> = {
  principal: 'Principal', tecido: 'Tecido', madeira: 'Madeira', metal: 'Metal', vidro: 'Vidro', pedra: 'Pedra', inox: 'Inox',
  plastico: 'Plástico', borracha: 'Borracha', laca: 'Laca', luz: 'Luz', piso: 'Piso', paredes: 'Paredes',
  batente: 'Batente', folha: 'Folha', aluminio: 'Alumínio', pessoa: 'Pessoa',
}

function mat(slot: string, cor?: string) {
  const m = new THREE.MeshStandardMaterial({ color: cor ?? PADRAO[slot] ?? '#B0A898', roughness: slot === 'metal' || slot === 'inox' ? 0.45 : 0.8,
    metalness: slot === 'metal' || slot === 'inox' ? 0.3 : 0 })
  if (slot === 'vidro') { m.transparent = true; m.opacity = 0.35; m.roughness = 0.05 }
  if (slot === 'luz') { m.emissive = new THREE.Color('#FFE8B8'); m.emissiveIntensity = 0.8 }
  return m
}
/** caixa em mm (largura x, profundidade y, altura z), apoiada no z0, centrada em (cx, cy) no sistema do projeto */
function caixa(slot: string, lx: number, ly: number, lz: number, cx = 0, cy = 0, z0 = 0) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(lx / 1000, lz / 1000, ly / 1000), mat(slot))
  m.position.copy(paraCena([cx, cy, z0 + lz / 2])); m.castShadow = true; m.receiveShadow = true
  m.userData.slot = slot
  return m
}
/** componente: grupo com chave e rótulo; `pivo` (mm, no sistema do objeto) vira a origem — é em torno dele que gira */
function comp(chave: string, nome: string, pivo: number[] = [0, 0, 0]) {
  const g = new THREE.Group(); g.name = chave
  g.userData.componente = chave; g.userData.rotulo = nome
  g.position.copy(paraCena(pivo))
  return g
}
const em = (g: any, ...filhos: any[]) => { filhos.forEach(f => g.add(f)); return g }
/** posiciona uma peça relativa ao pivô do componente */
const rel = (m: any, pivo: number[]) => { m.position.sub(paraCena(pivo)); return m }

type Construtor = (w: number, d: number, h: number) => any
const MODELOS: Record<string, [string, Construtor]> = {
  CAIXA: ['Caixa', (w, d, h) => em(new THREE.Group(), em(comp('corpo', 'Corpo'), caixa('principal', w, d, h)))],
  SOFA: ['Sofá', (w, d, h) => {
    const g = new THREE.Group(), braco = 180, assento = 440, lug = Math.max(2, Math.round((w - 2 * braco) / 620))
    g.add(em(comp('base', 'Base'), caixa('madeira', w - 40, d - 40, 120, 0, 0, 0)))
    g.add(em(comp('braco-esquerdo', 'Braço esquerdo'), caixa('tecido', braco, d, h - 200, -w / 2 + braco / 2, 0, 120)))
    g.add(em(comp('braco-direito', 'Braço direito'), caixa('tecido', braco, d, h - 200, w / 2 - braco / 2, 0, 120)))
    g.add(em(comp('encosto', 'Encosto'), caixa('tecido', w - 2 * braco, 200, h - 120, 0, d / 2 - 100, 120)))
    const lw = (w - 2 * braco) / lug
    for (let i = 0; i < lug; i++) {
      const x = -w / 2 + braco + lw * (i + 0.5)
      g.add(em(comp(`assento-${i + 1}`, `Assento ${i + 1}`), caixa('tecido', lw - 10, d - 220, assento - 120, x, -100, 120)))
      g.add(em(comp(`almofada-${i + 1}`, `Almofada ${i + 1}`), caixa('tecido', lw - 80, 140, 380, x, d / 2 - 260, assento)))
    }
    return g
  }],
  POLTRONA: ['Poltrona', (w, d, h) => MODELOS.SOFA[1](Math.max(w, 700), d, h)],
  MESA: ['Mesa', (w, d, h) => {
    const g = new THREE.Group(), t = 40
    g.add(em(comp('tampo', 'Tampo'), caixa('madeira', w, d, t, 0, 0, h - t)))
    ;[[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([sx, sy], i) =>
      g.add(em(comp(`pe-${i + 1}`, `Pé ${i + 1}`), caixa('madeira', 60, 60, h - t, sx * (w / 2 - 60), sy * (d / 2 - 60), 0))))
    return g
  }],
  CADEIRA: ['Cadeira', (w, d, h) => {
    const g = new THREE.Group(), s = 450
    g.add(em(comp('assento', 'Assento'), caixa('tecido', w, d, 60, 0, 0, s - 60)))
    g.add(em(comp('encosto', 'Encosto'), caixa('tecido', w, 50, h - s, 0, d / 2 - 25, s)))
    ;[[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([sx, sy], i) =>
      g.add(em(comp(`pe-${i + 1}`, `Pé ${i + 1}`), caixa('madeira', 35, 35, s - 60, sx * (w / 2 - 30), sy * (d / 2 - 30), 0))))
    return g
  }],
  ARMARIO: ['Armário', (w, d, h) => {
    const g = new THREE.Group(), t = 18, frente = -d / 2, n = w > 900 ? 2 : 1, pw = (w - 4) / n
    g.add(em(comp('lateral-esquerda', 'Lateral esquerda'), caixa('laca', t, d, h, -w / 2 + t / 2, 0, 0)))
    g.add(em(comp('lateral-direita', 'Lateral direita'), caixa('laca', t, d, h, w / 2 - t / 2, 0, 0)))
    g.add(em(comp('base', 'Base'), caixa('laca', w - 2 * t, d, t, 0, 0, 80)))
    g.add(em(comp('tampo', 'Tampo'), caixa('laca', w - 2 * t, d, t, 0, 0, h - t)))
    g.add(em(comp('fundo', 'Fundo'), caixa('laca', w - 2 * t, 6, h - 80, 0, d / 2 - 3, 80)))
    g.add(em(comp('rodape', 'Rodapé'), caixa('laca', w - 2 * t, t, 80, 0, frente + 40, 0)))
    for (let i = 1; i <= 3; i++) g.add(em(comp(`prateleira-${i}`, `Prateleira ${i}`), caixa('laca', w - 2 * t, d - 30, t, 0, 15, 80 + i * (h - 80) / 4)))
    for (let i = 0; i < n; i++) {
      const esq = i === 0, xh = -w / 2 + 2 + (esq ? 0 : pw * 2), sinal = esq ? 1 : -1
      const pivo = [xh, frente - 10, 80], chave = n === 1 ? 'porta' : esq ? 'porta-esquerda' : 'porta-direita'
      const porta = comp(chave, n === 1 ? 'Porta' : esq ? 'Porta esquerda' : 'Porta direita', pivo)
      porta.add(rel(caixa('laca', pw - 3, t, h - 84, xh + sinal * (pw - 3) / 2, frente - 10, 80), pivo))
      porta.add(em(comp(`${chave}/puxador`, 'Puxador', [0, 0, 0]),
        rel(caixa('metal', 16, 30, 180, xh + sinal * (pw - 50), frente - 30, 80 + (h - 84) / 2 - 90), pivo)))
      g.add(porta)
    }
    return g
  }],
  APARADOR: ['Aparador', (w, d, h) => MODELOS.ARMARIO[1](w, d, h)],
  CAMA: ['Cama', (w, d, h) => {
    const g = new THREE.Group()
    g.add(em(comp('base', 'Base'), caixa('madeira', w, d, 300)))
    g.add(em(comp('colchao', 'Colchão'), caixa('tecido', w - 40, d - 60, 250, 0, -20, 300)))
    g.add(em(comp('cabeceira', 'Cabeceira'), caixa('tecido', w + 100, 80, Math.max(h, 1000), 0, d / 2 + 40, 0)))
    g.add(em(comp('travesseiro-1', 'Travesseiro 1'), caixa('plastico', w / 2 - 80, 400, 120, -w / 4, d / 2 - 300, 550)))
    g.add(em(comp('travesseiro-2', 'Travesseiro 2'), caixa('plastico', w / 2 - 80, 400, 120, w / 4, d / 2 - 300, 550)))
    return g
  }],
  TAPETE: ['Tapete', (w, d) => em(new THREE.Group(), em(comp('tapete', 'Tapete'), caixa('tecido', w, d, 12)))],
  LUMINARIA: ['Luminária', (w, _d, h) => {
    const g = new THREE.Group()
    g.add(em(comp('base', 'Base'), caixa('metal', w * 0.8, w * 0.8, 30)))
    g.add(em(comp('haste', 'Haste'), caixa('metal', 25, 25, h - 300, 0, 0, 30)))
    const cupula = em(comp('cupula', 'Cúpula'), caixa('tecido', w, w, 300, 0, 0, h - 300))
    const luz = new THREE.PointLight('#FFE2B0', 1.2, 4, 2); luz.position.copy(paraCena([0, 0, h - 200])); cupula.add(luz)
    g.add(cupula)
    return g
  }],
  GELADEIRA: ['Geladeira', (w, d, h) => {
    const g = new THREE.Group(), frente = -d / 2, hf = h * 0.3, parede = 40
    g.add(em(comp('corpo', 'Corpo'), caixa('inox', w, d - 40, h, 0, 20, 0)))
    g.add(em(comp('interior', 'Interior'), caixa('plastico', w - 2 * parede, d - 100, h - hf - 2 * parede, 0, 0, parede)))
    for (let i = 1; i <= 3; i++) g.add(em(comp(`prateleira-${i}`, `Prateleira ${i}`), caixa('vidro', w - 2 * parede - 10, d - 140, 6, 0, 10, parede + i * (h - hf - parede) / 4)))
    g.add(em(comp('gaveta-legumes', 'Gaveta de legumes', [0, frente + 30, parede]), rel(caixa('plastico', w - 2 * parede - 20, d - 160, 220, 0, 10, parede + 10), [0, frente + 30, parede])))
    g.add(em(comp('luz-interna', 'Luz interna'), caixa('luz', 120, 40, 20, 0, d / 2 - 120, h - hf - parede - 30)))
    const porta = (chave: string, nome: string, z0: number, alt: number) => {
      const pivo = [w / 2, frente, z0]
      const p = comp(chave, nome, pivo)
      p.add(rel(caixa('inox', w, 50, alt - 6, 0, frente - 25, z0), pivo))
      p.add(em(comp(`${chave}/puxador`, 'Puxador'), rel(caixa('metal', 25, 40, Math.min(400, alt * 0.6), -w / 2 + 60, frente - 70, z0 + alt * 0.2), pivo)))
      p.add(em(comp(`${chave}/suporte-garrafas`, 'Suporte de garrafas'), rel(caixa('plastico', w - 120, 90, 80, 0, frente + 60, z0 + 120), pivo)))
      return p
    }
    g.add(porta('porta-geladeira', 'Porta da geladeira', 0, h - hf))
    g.add(porta('porta-freezer', 'Porta do freezer', h - hf, hf))
    return g
  }],
}
MODELOS.PESSOA = ['Pessoa (escala)', (w, _d, h) => {
  const g = new THREE.Group(), k = h / 1750, ombro = Math.max(w, 300) * 0.44
  const esfera = (r: number, z: number) => {
    const m = new THREE.Mesh(new THREE.SphereGeometry(r / 1000, 24, 16), mat('pessoa'))
    m.position.copy(paraCena([0, 0, z])); m.castShadow = true; m.userData.slot = 'pessoa'
    return m
  }
  for (const [lado, x] of [['esquerda', -1], ['direita', 1]] as const) {
    const quadril = [x * 95 * k, 0, 900 * k]
    g.add(em(comp(`perna-${lado}`, `Perna ${lado}`, quadril), rel(caixa('pessoa', 130 * k, 150 * k, 880 * k, x * 95 * k, 0, 20 * k), quadril)))
    const ombroP = [x * (ombro / 2 + 45 * k), 0, 1430 * k]
    g.add(em(comp(`braco-${lado}`, `Braço ${lado}`, ombroP), rel(caixa('pessoa', 90 * k, 100 * k, 640 * k, ombroP[0], 0, 790 * k), ombroP)))
  }
  g.add(em(comp('tronco', 'Tronco'), caixa('pessoa', ombro, 230 * k, 560 * k, 0, 0, 900 * k)))
  g.add(em(comp('cabeca', 'Cabeça'), esfera(110 * k, 1610 * k)))
  return g
}]

// ---- porta, janela e passagem --------------------------------------------------------------------------------------
// O grupo da abertura vive no sistema da parede (metros do three.js): x ao longo da parede (0 = canto esquerdo do
// vão), y para cima (0 = peitoril), z perpendicular; a parede ocupa z de 0 a s·E (s = +1 se o lado de fora for +z).
// Folhas de porta têm userData.abre (sinal do giro que abre para dentro do ambiente); a folha de correr da janela tem
// userData.desliza (quanto anda, em metros, quando aberta).
function montarAbertura(n: No, E: number, s: number) {
  const g = new THREE.Group()
  const [L, , H] = n.dimensoes_mm ?? [800, 40, 2100]
  const p = n.propriedades ?? {}, tipo = p.tipo_abertura ?? 'PORTA'
  const zmin = Math.min(0, s * E) - 10, zmax = Math.max(0, s * E) + 10
  const bx = (slot: string, x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(Math.abs(x1 - x0) / 1000, Math.abs(y1 - y0) / 1000, Math.abs(z1 - z0) / 1000), mat(slot))
    m.position.set((x0 + x1) / 2000, (y0 + y1) / 2000, (z0 + z1) / 2000)
    m.castShadow = true; m.receiveShadow = true; m.userData.slot = slot
    return m
  }
  const grupoComp = (chave: string, nome: string, x = 0, z = 0) => {
    const c = new THREE.Group(); c.name = chave; c.userData.componente = chave; c.userData.rotulo = nome; c.position.set(x / 1000, 0, z / 1000)
    return c
  }
  const batente = grupoComp('batente', 'Batente')
  batente.add(bx('batente', -40, 0, 0, H + 40, zmin, zmax), bx('batente', L, L + 40, 0, H + 40, zmin, zmax), bx('batente', -40, L + 40, H, H + 40, zmin, zmax))
  if (tipo === 'JANELA') batente.add(bx('batente', -40, L + 40, -30, 0, zmin - 30 * s, zmax))
  g.add(batente)
  if (tipo === 'PORTA') {
    const duas = Number(p.folhas) === 2
    const folhas: [string, string, number, number][] = duas
      ? [['folha-esquerda', 'Folha esquerda', 0, L / 2], ['folha-direita', 'Folha direita', L, -L / 2]]
      : [['folha', 'Folha', p.lado === 'DIREITA' ? L : 0, p.lado === 'DIREITA' ? -L : L]]
    for (const [chave, nome, x, larg] of folhas) {
      const f = grupoComp(chave, nome, x, -s * 25)
      const a = larg > 0 ? 4 : larg + 4, b = larg > 0 ? larg - 4 : -4
      f.add(bx('folha', a, b, 6, H - 4, -20, 20))
      const mac = grupoComp(`${chave}/macaneta`, 'Maçaneta')
      const xm = larg > 0 ? larg - 70 : larg + 70
      mac.add(bx('metal', xm - 60, xm + 60, 1000, 1025, -55, -20), bx('metal', xm - 60, xm + 60, 1000, 1025, 20, 55))
      f.add(mac)
      f.userData.abre = (larg > 0 ? 1 : -1) * s
      g.add(f)
    }
  } else if (tipo === 'JANELA') {
    const zc = s * E / 2
    const painel = (chave: string, nome: string, x0: number, x1: number, dz: number) => {
      const f = grupoComp(chave, nome)
      const z = zc + dz
      f.add(bx('vidro', x0 + 40, x1 - 40, 40, H - 40, z - 3, z + 3))
      f.add(bx('aluminio', x0, x1, 0, 40, z - 15, z + 15), bx('aluminio', x0, x1, H - 40, H, z - 15, z + 15),
        bx('aluminio', x0, x0 + 40, 40, H - 40, z - 15, z + 15), bx('aluminio', x1 - 40, x1, 40, H - 40, z - 15, z + 15))
      return f
    }
    g.add(painel('folha-fixa', 'Folha fixa', L / 2 - 30, L, 16 * s))
    const movel = painel('folha-movel', 'Folha de correr', 0, L / 2 + 30, -16 * s)
    movel.userData.desliza = (L / 2 - 60) / 1000
    g.add(movel)
  }
  return g
}

export const NOMES_MODELOS = Object.fromEntries(Object.entries(MODELOS).map(([k, [n]]) => [k, n]))

function rotulo(texto: string) {
  const cv = document.createElement('canvas'); cv.width = 320; cv.height = 72
  const x = cv.getContext('2d')!
  x.fillStyle = 'rgba(255,255,255,0.96)'; x.fillRect(0, 4, 320, 64)
  x.strokeStyle = '#7C7562'; x.lineWidth = 3; x.strokeRect(1.5, 5.5, 317, 61)
  x.fillStyle = '#1A1A1A'; x.font = '600 38px Montserrat, Segoe UI, sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'
  x.fillText(texto, 160, 37)
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), depthTest: false, transparent: true }))
  sp.scale.set(1.5, 0.34, 1); sp.renderOrder = 10; sp.userData.cota = true
  return sp
}

function componentesDe(o: any): Componente[] {
  const out: Componente[] = []
  o.children.forEach((c: any) => {
    if (c.userData.componente) {
      const slots = new Set<string>()
      c.traverse((m: any) => { if (m.isMesh && m.userData.slot) slots.add(m.userData.slot) })
      out.push({ chave: c.userData.componente, nome: c.userData.rotulo, filhos: componentesDe(c), slots: [...slots] })
    } else if (!c.isLight) out.push(...componentesDe(c))
  })
  return out
}

// ---- visualizador ----------------------------------------------------------------------------------------------------

export class EditorCena {
  renderer: any; cena: any; camera: any; orbita: any; alcas: any; raiz: any
  objetos = new Map<string, any>()      // chave do nó → Object3D
  nos = new Map<string, No>()
  selecao: Selecao = null
  dentroDe: string | null = null        // objeto "aberto" para selecionar componentes
  aoSelecionar?: (s: Selecao) => void
  aoSoltar?: (s: Selecao, posicao_mm: number[], rotacao_q: number[]) => void
  aoSoltarParede?: (s: Selecao, d: { deslocamento_mm: number; altura_mm: number }) => void
  aoSoltarAbertura?: (s: Selecao, d: { distancia_mm: number; peitoril_mm: number }) => void
  planta = false                         // vista de cima (2D), com as cotas das paredes
  private paredesDe = new Map<string, any[]>()  // ambiente → grupos das paredes (na ordem do contorno)
  private cotas: any[] = []
  private perspectiva: any
  private sol: any
  private modo: 'translate' | 'rotate' = 'translate'
  obterModelo?: (produtoId: number) => Promise<ArrayBuffer>
  private realce: any = null; private quadro = 0; private parar = false; private arrastou = false
  private glbs = new Map<string, Promise<any>>()

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.shadowMap.enabled = true
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    host.appendChild(this.renderer.domElement)
    this.cena = new THREE.Scene(); this.cena.background = new THREE.Color('#ECE9E2')
    this.cena.add(new THREE.HemisphereLight('#FFFFFF', '#B5AA98', 0.95))
    const sol = new THREE.DirectionalLight('#FFF6E8', 1.5); sol.position.set(8, 12, 6); sol.castShadow = true; this.sol = sol
    sol.shadow.mapSize.set(2048, 2048); Object.assign(sol.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15 })
    this.cena.add(sol)
    const grade = new THREE.GridHelper(40, 40, '#C9C2B4', '#DDD7CC'); grade.userData.fixo = true; this.cena.add(grade)
    this.raiz = new THREE.Group(); this.cena.add(this.raiz)
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.02, 400)
    this.camera.position.set(6, 7, 9)
    this.perspectiva = this.camera
    this.orbita = new OrbitControls(this.camera, this.renderer.domElement); this.orbita.enableDamping = true
    this.alcas = new TransformControls(this.camera, this.renderer.domElement)
    this.alcas.addEventListener('dragging-changed', (e: any) => {
      this.orbita.enabled = !e.value
      if (e.value) this.arrastou = true
      else this.soltou()
    })
    this.cena.add(this.alcas.getHelper ? this.alcas.getHelper() : this.alcas)
    // parede: enquanto arrasta, a parede anda (alça azul) e cresce ou baixa (alça verde) na tela
    this.alcas.addEventListener('objectChange', () => {
      const s = this.selecao
      if (s?.parede == null) return
      const wg = this.paredesDe.get(s.chave)?.[s.parede]
      if (!wg) return
      wg.userData.corpo.position.z = wg.userData.alca.position.z
      wg.userData.malha.scale.y = Math.max(0.03, wg.userData.alca.position.y / (wg.userData.altura / 1000))
    })
    this.renderer.domElement.addEventListener('pointerdown', this.aoApertar)
    this.renderer.domElement.addEventListener('pointerup', this.aoClicar)
    this.renderer.domElement.addEventListener('dblclick', this.aoDuploClique)
    this.ajustar()
    const laco = () => { if (this.parar) return; this.quadro = requestAnimationFrame(laco); this.orbita.update(); this.cortarParedes(); this.realce?.update?.(); this.renderer.render(this.cena, this.camera) }
    laco()
  }

  /** "maquete": esconde as paredes entre a câmera e o ambiente, para ver e mexer no que está dentro */
  cortar = true
  private paredes: any[] = []  // grupos das paredes (com a normal para fora)
  private cortarParedes() {
    const n = new THREE.Vector3(), p = new THREE.Vector3(), q = new THREE.Quaternion()
    // a parede selecionada (ou a da porta/janela selecionada) fica sempre visível
    const s = this.selecao, tipoSel = s ? this.nos.get(s.chave)?.tipo : null
    const sel = s?.parede != null ? this.paredesDe.get(s.chave)?.[s.parede]
      : tipoSel === 'ABERTURA' ? this.objetos.get(s!.chave)?.parent?.parent : null
    for (const m of this.paredes) {
      if (!this.cortar || this.planta || m === sel) { m.visible = true; continue }
      m.getWorldPosition(p); m.parent.getWorldQuaternion(q)
      n.copy(m.userData.normal).applyQuaternion(q)
      m.visible = n.dot(p.sub(this.camera.position).negate()) <= 0
    }
  }

  ajustar() {
    const w = this.host.clientWidth || 800, h = this.host.clientHeight || 500
    this.renderer.setSize(w, h)
    this.perspectiva.aspect = w / h; this.perspectiva.updateProjectionMatrix()
    if (this.camera.isOrthographicCamera) {
      const t = this.camera.top
      this.camera.left = -t * w / h; this.camera.right = t * w / h; this.camera.updateProjectionMatrix()
    }
  }

  // monta (ou remonta) a cena inteira a partir dos nós; a seleção é preservada
  montar(nos: No[]) {
    this.alcas.detach()
    while (this.raiz.children.length) this.raiz.remove(this.raiz.children[0])
    this.objetos.clear(); this.nos.clear(); this.paredes = []; this.paredesDe.clear(); this.cotas = []
    nos.forEach(n => this.nos.set(n.chave, n))
    const filhos = new Map<string | null, No[]>()
    nos.forEach(n => { const l = filhos.get(n.pai) ?? []; l.push(n); filhos.set(n.pai, l) })
    const criar = (n: No, pai: any) => {
      if (n.tipo === 'ABERTURA') {  // vive no grupo da sua parede (andar com ela)
        const wg = this.paredesDe.get(n.pai ?? '')?.[n.propriedades?.parede]
        if (!wg) return
        const o = this.abertura(n, wg)
        wg.userData.corpo.add(o); this.objetos.set(n.chave, o)
        return
      }
      const o = this.objeto(n)
      pai.add(o); this.objetos.set(n.chave, o)
      ;(filhos.get(n.chave) ?? []).forEach(f => criar(f, n.tipo === 'OBJETO' ? (o.userData.corpo ?? o) : o))
    }
    ;(filhos.get(null) ?? []).forEach(n => criar(n, this.raiz))
    this.selecionar(this.selecao && this.objetos.has(this.selecao.chave) ? this.selecao : null, false)
  }

  private objeto(n: No) {
    const o = new THREE.Group()
    o.position.copy(paraCena(n.posicao_mm)); o.quaternion.copy(qParaCena(n.rotacao_q))
    o.userData.no = n.chave; o.visible = n.visivel
    if (n.tipo === 'AMBIENTE') o.add(this.ambiente(n))
    if (n.tipo === 'OBJETO') {
      const corpo = this.modelo(n); o.add(corpo); o.userData.corpo = corpo
      this.aplicarComponentes(n, corpo)
    }
    return o
  }

  private ambiente(n: No) {
    const g = new THREE.Group(), pr = n.propriedades, c: number[][] = pr.contorno_mm ?? [], PD = pr.pe_direito_mm ?? 2700
    if (c.length < 3) return g
    const forma = new THREE.Shape(c.map(([x, y]) => new THREE.Vector2(x / 1000, y / 1000)))
    const piso = new THREE.Mesh(new THREE.ShapeGeometry(forma), new THREE.MeshStandardMaterial({ color: n.materiais.piso?.cor ?? '#C9A97F', roughness: 0.85 }))
    piso.rotation.x = -Math.PI / 2; piso.receiveShadow = true; piso.userData.slot = 'piso'
    g.add(piso)
    const corPadrao = n.materiais.paredes?.cor ?? '#EEE9E0', k = c.length
    const area = c.reduce((s, p, i) => s + p[0] * c[(i + 1) % k][1] - c[(i + 1) % k][0] * p[1], 0), s = area > 0 ? 1 : -1
    const dir = (i: number) => { const a = c[i % k], b = c[(i + 1) % k]; const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / L, (b[1] - a[1]) / L] }
    const convexo = (v: number) => { const a = dir((v - 1 + k) % k), b = dir(v); return s * (a[0] * b[1] - a[1] * b[0]) > 0 }
    const aberturas = [...this.nos.values()].filter(x => x.tipo === 'ABERTURA' && x.pai === n.chave)
    const grupos: any[] = []
    for (let i = 0; i < k; i++) {
      const a = c[i], b = c[(i + 1) % k], L = Math.hypot(b[0] - a[0], b[1] - a[1])
      const cfg = (pr.paredes ?? [])[i] ?? {}, H = cfg.altura_mm ?? PD, E = cfg.espessura_mm ?? 120
      const x0 = -L / 2 - (convexo(i) ? E : 0), x1 = L / 2 + (convexo((i + 1) % k) ? E : 0)
      // contorno da parede com os vãos: porta (no chão) vira recorte da borda; janela vira furo
      const vaos = aberturas.filter(x => x.propriedades?.parede === i).map(x => {
        const xa = -L / 2 + (x.propriedades.distancia_mm ?? 0), larg = x.dimensoes_mm?.[0] ?? 800, alt = x.dimensoes_mm?.[2] ?? 2100
        const ya = x.propriedades.peitoril_mm ?? 0
        return { xa, xb: xa + larg, ya, yb: Math.min(ya + alt, H - 1) }
      }).sort((p, q) => p.xa - q.xa)
      const contorno = new THREE.Shape(); contorno.moveTo(x0 / 1000, 0)
      for (const v of vaos.filter(v => v.ya < 1)) {
        contorno.lineTo(v.xa / 1000, 0); contorno.lineTo(v.xa / 1000, v.yb / 1000); contorno.lineTo(v.xb / 1000, v.yb / 1000); contorno.lineTo(v.xb / 1000, 0)
      }
      contorno.lineTo(x1 / 1000, 0); contorno.lineTo(x1 / 1000, H / 1000); contorno.lineTo(x0 / 1000, H / 1000); contorno.lineTo(x0 / 1000, 0)
      for (const v of vaos.filter(v => v.ya >= 1)) {
        const f = new THREE.Path(); f.moveTo(v.xa / 1000, v.ya / 1000); f.lineTo(v.xb / 1000, v.ya / 1000); f.lineTo(v.xb / 1000, v.yb / 1000); f.lineTo(v.xa / 1000, v.yb / 1000); f.lineTo(v.xa / 1000, v.ya / 1000)
        contorno.holes.push(f)
      }
      const geo = new THREE.ExtrudeGeometry(contorno, { depth: E / 1000, bevelEnabled: false })
      if (s < 0) geo.translate(0, 0, -E / 1000)
      const malha = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: cfg.cor ?? corPadrao, roughness: 0.9 }))
      malha.castShadow = true; malha.receiveShadow = true; malha.userData.slot = 'paredes'
      const wg = new THREE.Group()
      wg.position.copy(paraCena([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0]))
      wg.rotation.y = Math.atan2(b[1] - a[1], b[0] - a[0])
      const corpo = new THREE.Group(); corpo.add(malha); wg.add(corpo)
      const alca = new THREE.Object3D(); alca.position.set(0, H / 1000, 0); wg.add(alca)
      wg.userData = { no: n.chave, parede: i, s, comprimento: L, altura: H, espessura: E, corpo, malha, alca,
        normal: new THREE.Vector3(s * (b[1] - a[1]) / L, 0, s * (b[0] - a[0]) / L) }
      g.add(wg); grupos.push(wg); this.paredes.push(wg)
      // cota (aparece na planta)
      const cota = rotulo(`${Math.round(L).toLocaleString('pt-BR')} mm`)
      const off = paraCena([(a[0] + b[0]) / 2 + wg.userData.normal.x * (E + 350), (a[1] + b[1]) / 2 - wg.userData.normal.z * (E + 350), H + 50])
      cota.position.copy(off); cota.visible = this.planta; g.add(cota); this.cotas.push(cota)
    }
    this.paredesDe.set(n.chave, grupos)
    return g
  }

  private abertura(n: No, wg: any) {
    const o = new THREE.Group(), p = n.propriedades ?? {}
    o.position.set((-wg.userData.comprimento / 2 + (p.distancia_mm ?? 0)) / 1000, (p.peitoril_mm ?? 0) / 1000, 0)
    o.userData.no = n.chave; o.visible = n.visivel
    const corpo = montarAbertura(n, wg.userData.espessura, wg.userData.s)
    this.pintar(corpo, n.materiais)
    o.add(corpo); o.userData.corpo = corpo
    this.aplicarComponentes(n, corpo)
    return o
  }

  /** alterações de componente que deixam a porta/janela aberta na fração f (0 fechada, 1 aberta) */
  abrirAbertura(chave: string, f: number): { componente: string; alteracoes: any }[] {
    const corpo = this.objetos.get(chave)?.userData.corpo, out: { componente: string; alteracoes: any }[] = []
    corpo?.traverse((c: any) => {
      if (c.userData.abre) out.push({ componente: c.userData.componente, alteracoes: { rotacao_q: qDeCena(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), c.userData.abre * f * THREE.MathUtils.degToRad(95))) } })
      if (c.userData.desliza) out.push({ componente: c.userData.componente, alteracoes: { posicao_mm: deCena(new THREE.Vector3(-c.userData.desliza * f, 0, 0)).map(v => Math.round(v * 10) / 10) } })
    })
    return out
  }

  /** vista de cima (planta 2D, câmera ortográfica) ou 3D */
  vista(planta: boolean) {
    this.planta = planta
    if (planta) {
      const caixa = new THREE.Box3().setFromObject(this.raiz), c = caixa.isEmpty() ? new THREE.Vector3() : caixa.getCenter(new THREE.Vector3())
      const t = caixa.isEmpty() ? 5 : Math.max(caixa.max.x - caixa.min.x, caixa.max.z - caixa.min.z) * 0.62 + 0.6
      const a = (this.host.clientWidth || 800) / (this.host.clientHeight || 500)
      const cam = new THREE.OrthographicCamera(-t * a, t * a, t, -t, 0.01, 300)
      cam.up.set(0, 0, -1); cam.position.set(c.x, 60, c.z); cam.lookAt(c.x, 0, c.z)
      this.camera = cam; this.orbita.object = cam; this.orbita.target.set(c.x, 0, c.z); this.orbita.enableRotate = false
    } else {
      this.camera = this.perspectiva; this.orbita.object = this.perspectiva; this.orbita.enableRotate = true
      this.enquadrar()
    }
    this.alcas.camera = this.camera
    this.sol.castShadow = !planta  // de cima, sombra só atrapalha a leitura da planta
    this.cotas.forEach(x => { x.visible = planta })
    this.orbita.update()
  }

  private modelo(n: No) {
    const [w, d, h] = n.dimensoes_mm ?? [500, 500, 500]
    const tipo = (n.modelo ?? '').split(':')
    let g: any
    if (tipo[0] === 'produto' && this.obterModelo) {
      g = MODELOS.CAIXA[1](w, d, h)
      this.vestirGlb(n, g, +tipo[1], w, d, h)
    } else {
      const chave = (tipo[1] ?? 'CAIXA').toUpperCase()
      g = (MODELOS[chave] ?? MODELOS.CAIXA)[1](w, d, h)
    }
    this.pintar(g, n.materiais)
    return g
  }

  private vestirGlb(n: No, g: any, produtoId: number, w: number, d: number, h: number) {
    const k = `${produtoId}`
    let p = this.glbs.get(k)
    if (!p) { p = this.obterModelo!(produtoId).then(b => new Promise((ok, falha) => new GLTFLoader().parse(b, '', (x: any) => ok(x.scene), falha))); this.glbs.set(k, p) }
    p.then((cena: any) => {
      const modelo = cena.clone(true), caixa = new THREE.Box3().setFromObject(modelo), tam = new THREE.Vector3(), centro = new THREE.Vector3()
      caixa.getSize(tam); caixa.getCenter(centro)
      const enc = new THREE.Group()
      modelo.position.set(-centro.x, -caixa.min.y, -centro.z)
      enc.add(modelo); enc.scale.set(w / 1000 / (tam.x || 1), h / 1000 / (tam.y || 1), d / 1000 / (tam.z || 1))
      // cada nó com malha do GLB vira um componente selecionável (o nome do nó é a chave)
      modelo.traverse((o: any) => {
        if (o !== modelo && o.name && o.children.some((c: any) => c.isMesh) || (o.isMesh && o.parent === modelo)) {
          o.userData.componente = (o.name || `parte-${o.id}`).toLowerCase().replace(/[^a-z0-9_-]+/g, '-').slice(0, 60)
          o.userData.rotulo = o.name || 'Parte'
        }
        if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.userData.slot = o.userData.slot ?? 'principal' }
      })
      while (g.children.length) g.remove(g.children[0])
      g.add(enc)
      this.aplicarComponentes(n, g)
      if (this.selecao?.chave === n.chave) this.selecionar(this.selecao, false)
    }).catch(() => undefined)
  }

  private pintar(g: any, materiais: Record<string, any>) {
    g.traverse((m: any) => {
      if (!m.isMesh) return
      const def = materiais[m.userData.slot] ?? materiais.principal
      if (!def) return
      m.material = m.material.clone()
      if (def.cor) m.material.color = new THREE.Color(def.cor)
      if (def.rugosidade != null) m.material.roughness = def.rugosidade
      if (def.metalico != null) m.material.metalness = def.metalico
    })
  }

  private aplicarComponentes(n: No, corpo: any) {
    Object.entries(n.componentes ?? {}).forEach(([chave, alt]: [string, any]) => {
      const c = this.componenteObj(corpo, chave)
      if (!c) return
      if (!c.userData.repouso) c.userData.repouso = { p: c.position.clone(), q: c.quaternion.clone() }
      if (alt.posicao_mm) c.position.copy(paraCena(alt.posicao_mm))
      if (alt.rotacao_q) c.quaternion.copy(qParaCena(alt.rotacao_q))
      if (alt.visivel === false) c.visible = false
      if (alt.materiais) this.pintar(c, alt.materiais)
    })
  }

  private componenteObj(corpo: any, chave: string) {
    let achado: any = null
    corpo.traverse((o: any) => { if (!achado && o.userData.componente === chave) achado = o })
    return achado
  }

  componentes(chave: string): Componente[] {
    const o = this.objetos.get(chave)
    return o?.userData.corpo ? componentesDe(o.userData.corpo) : []
  }

  /** pose do componente (local ao objeto, mm e quatérnio do projeto) */
  poseComponente(chave: string, comp: string) {
    const c = this.componenteObj(this.objetos.get(chave)?.userData.corpo, comp)
    return c ? { posicao_mm: deCena(c.position), rotacao_q: qDeCena(c.quaternion) } : null
  }

  // ---- seleção ----------------------------------------------------------------------------------------------------
  private alvo(s: Selecao) {
    if (!s) return null
    if (s.parede != null) return this.paredesDe.get(s.chave)?.[s.parede]?.userData.alca ?? null
    const o = this.objetos.get(s.chave)
    return s.componente ? this.componenteObj(o?.userData.corpo, s.componente) : o
  }

  selecionar(s: Selecao, avisar = true) {
    this.selecao = s
    if (this.realce) { this.cena.remove(this.realce); this.realce = null }
    const alvo = this.alvo(s), no = s ? this.nos.get(s.chave) : null
    const al = this.alcas
    al.space = 'world'; al.showX = true; al.showY = true; al.showZ = true; al.setMode(this.modo)
    if (s?.parede != null) {
      // parede: alça azul anda na perpendicular, verde muda a altura
      const wg = this.paredesDe.get(s.chave)?.[s.parede]
      if (wg && no) {
        this.realce = new THREE.BoxHelper(wg.userData.malha, '#C9A227'); this.cena.add(this.realce)
        if (!no.bloqueado) { al.attach(alvo); al.space = 'local'; al.showX = false; al.setMode('translate') } else al.detach()
      } else al.detach()
    } else if (alvo && no && no.tipo !== 'IMOVEL' && no.tipo !== 'PAVIMENTO') {
      this.realce = new THREE.BoxHelper(alvo, s?.componente ? '#2F7DD1' : '#C9A227'); this.cena.add(this.realce)
      if (!no.bloqueado) {
        al.attach(alvo)
        if (no.tipo === 'ABERTURA' && !s?.componente) {  // abertura corre ao longo da parede (janela também sobe/desce)
          al.space = 'local'; al.showZ = false; al.showY = no.propriedades?.tipo_abertura === 'JANELA'; al.setMode('translate')
        }
      } else al.detach()
    } else al.detach()
    if (avisar) this.aoSelecionar?.(s)
  }

  modoAlcas(m: 'translate' | 'rotate') { this.modo = m; this.selecionar(this.selecao, false) }
  passo(mm: number, graus: number) { this.alcas.setTranslationSnap(mm > 0 ? mm / 1000 : null); this.alcas.setRotationSnap(graus > 0 ? THREE.MathUtils.degToRad(graus) : null) }

  private soltou() {
    const s = this.selecao, alvo = this.alvo(s)
    if (!s || !alvo || !this.arrastou) return
    this.arrastou = false
    const no = this.nos.get(s.chave)
    if (s.parede != null) {
      const wg = this.paredesDe.get(s.chave)?.[s.parede]
      if (wg) this.aoSoltarParede?.(s, { deslocamento_mm: alvo.position.z * 1000 * wg.userData.s, altura_mm: alvo.position.y * 1000 })
      return
    }
    if (no?.tipo === 'ABERTURA' && !s.componente) {
      const wg = alvo.parent?.parent
      this.aoSoltarAbertura?.(s, { distancia_mm: alvo.position.x * 1000 + (wg?.userData.comprimento ?? 0) / 2, peitoril_mm: alvo.position.y * 1000 })
      return
    }
    this.aoSoltar?.(s, deCena(alvo.position), qDeCena(alvo.quaternion))
  }

  private toque = [0, 0]
  private aoApertar = (e: PointerEvent) => { this.toque = [e.clientX, e.clientY] }
  private escolher(e: MouseEvent) {
    const r = this.renderer.domElement.getBoundingClientRect()
    const ray = new THREE.Raycaster()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), this.camera)
    const visivel = (o: any) => { for (; o; o = o.parent) if (!o.visible) return false; return true }
    return ray.intersectObjects(this.raiz.children, true).find((h: any) => visivel(h.object) && !h.object.userData.cota)
  }
  private noDe(o: any): string | null { while (o && !o.userData.no) o = o.parent; return o?.userData.no ?? null }
  private selecaoDe(o: any): Selecao {
    while (o && !o.userData.no) o = o.parent
    if (!o) return null
    return o.userData.parede != null ? { chave: o.userData.no, parede: o.userData.parede } : { chave: o.userData.no }
  }
  private compDe(o: any, chaveNo: string): string | null {
    let c: string | null = null
    while (o && o.userData.no !== chaveNo) { if (!c && o.userData.componente) c = o.userData.componente; o = o.parent }
    return c
  }
  private aoClicar = (e: PointerEvent) => {
    if (Math.hypot(e.clientX - this.toque[0], e.clientY - this.toque[1]) > 4 || this.alcas.dragging) return  // foi arraste
    const hit = this.escolher(e)
    if (!hit) { this.dentroDe = null; this.selecionar(null); return }
    // dentro de um objeto aberto: clique escolhe o componente dele; fora, escolhe o objeto (ou o ambiente)
    if (this.dentroDe) {
      const comp = this.compDe(hit.object, this.dentroDe)
      if (comp && this.noDe(hit.object) === this.dentroDe) { this.selecionar({ chave: this.dentroDe, componente: comp }); return }
      this.dentroDe = null
    }
    this.selecionar(this.selecaoDe(hit.object))
  }
  private aoDuploClique = (e: MouseEvent) => {
    const hit = this.escolher(e), chave = hit ? this.noDe(hit.object) : null
    if (!chave || !['OBJETO', 'ABERTURA'].includes(this.nos.get(chave)?.tipo ?? '')) return
    this.dentroDe = chave
    const comp = this.compDe(hit.object, chave)
    this.selecionar(comp ? { chave, componente: comp } : { chave })
  }
  subirNivel() {
    const s = this.selecao
    if (s?.componente) {
      const pai = s.componente.includes('/') ? s.componente.slice(0, s.componente.lastIndexOf('/')) : null
      this.selecionar(pai ? { chave: s.chave, componente: pai } : { chave: s.chave })
    } else if (s?.parede != null) this.selecionar({ chave: s.chave })  // da parede sobe para o ambiente
    else { this.dentroDe = null; this.selecionar(null) }
  }

  enquadrar() {
    const caixa = new THREE.Box3().setFromObject(this.raiz)
    if (caixa.isEmpty()) return
    const c = caixa.getCenter(new THREE.Vector3()), t = caixa.getSize(new THREE.Vector3()).length()
    this.camera.position.set(c.x + t * 0.6, c.y + t * 0.7, c.z + t * 0.8); this.orbita.target.copy(c); this.orbita.update()
  }

  imagem(): string { this.renderer.render(this.cena, this.camera); return this.renderer.domElement.toDataURL('image/jpeg', 0.92) }

  destruir() {
    this.parar = true; cancelAnimationFrame(this.quadro)
    this.renderer.domElement.removeEventListener('pointerdown', this.aoApertar)
    this.renderer.domElement.removeEventListener('pointerup', this.aoClicar)
    this.renderer.domElement.removeEventListener('dblclick', this.aoDuploClique)
    this.alcas.dispose(); this.orbita.dispose(); this.renderer.dispose(); this.renderer.domElement.remove()
  }
}
