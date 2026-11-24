// claude-2 — Ambientes 3D: monta a cena (three.js) a partir da planta do ERP.
// Planta em metros vista de cima: (x, y). Na cena: x = x, z = y, y = altura. Parede i vai do vértice i ao i+1; a face
// interna fica sobre a linha da planta e a espessura vai para fora. Portas e janelas viram recortes exatos na parede.
import * as THREE from '../vendor/three/three.module.js'
import { OrbitControls } from '../vendor/three/OrbitControls.js'
import { SparkRenderer, SplatMesh } from '../vendor/spark/spark.module.min.js'
import { GLTFLoader } from '../vendor/three/GLTFLoader.js'

export type Abertura = { id: string; tipo: 'PORTA' | 'JANELA'; parede: number; inicio: number; largura: number; altura: number; peitoril: number }
export type Planta = { vertices: [number, number][]; pe_direito: number; aberturas: Abertura[] }
export type Item = { id: number; nome: string; forma: string; x: number; y: number; rotacao: number; largura: number; profundidade: number; altura: number; cor: string
  produto_id?: number; modelo?: string | null }

/** Lê um .glb (glTF 2.0 binário) e devolve a cena dele. */
export function lerGlb(bytes: ArrayBuffer): Promise<any> {
  return new Promise((ok, falha) => new GLTFLoader().parse(bytes, '', (g: any) => ok(g.scene), (e: any) => falha(new Error(`Modelo 3D inválido: ${e?.message ?? e}`))))
}

/** Encaixa o modelo nas medidas da ficha (largura em x, altura em y, profundidade em z), apoiado no piso e
 *  centrado: o que vale para planta, colisão e orçamento são as medidas comerciais do produto. */
export function encaixar(modelo: any, w: number, h: number, d: number) {
  const caixa = new THREE.Box3().setFromObject(modelo), tam = new THREE.Vector3(), centro = new THREE.Vector3()
  caixa.getSize(tam); caixa.getCenter(centro)
  const s = [w / (tam.x || 1), h / (tam.y || 1), d / (tam.z || 1)]
  const g = new THREE.Group()
  modelo.position.set(-centro.x, -caixa.min.y, -centro.z)
  g.add(modelo)
  g.scale.set(s[0], s[1], s[2])
  g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true } })
  return g
}
export type Materiais = { piso: string; paredes: string; teto: string; paredes_cor?: Record<string, string> }

const ESPESSURA = 0.12
const OLHOS = 1.6
const RAIO = 0.22

export const PISOS: Record<string, { nome: string; amostra: string }> = {
  MADEIRA_CLARA: { nome: 'Madeira clara', amostra: '#C9A97F' },
  MADEIRA_ESCURA: { nome: 'Madeira escura', amostra: '#6B4A33' },
  PORCELANATO_CLARO: { nome: 'Porcelanato claro 60 x 120', amostra: '#E4E0D8' },
  CIMENTO_QUEIMADO: { nome: 'Cimento queimado', amostra: '#A7A49E' },
  MARMORE: { nome: 'Mármore branco', amostra: '#F0EEEA' },
}

// ---- geometria da planta ----------------------------------------------------------------------------------------

export const comprimento = (a: number[], b: number[]) => Math.hypot(b[0] - a[0], b[1] - a[1])
const areaAssinada = (v: number[][]) => v.reduce((s, p, i) => { const q = v[(i + 1) % v.length]; return s + p[0] * q[1] - q[0] * p[1] }, 0) / 2

export function normalInterna(v: number[][], i: number): [number, number] {
  const a = v[i], b = v[(i + 1) % v.length]
  const L = comprimento(a, b) || 1, s = areaAssinada(v) > 0 ? 1 : -1
  return [(-(b[1] - a[1]) / L) * s, ((b[0] - a[0]) / L) * s]
}

export function dentro(x: number, y: number, v: number[][]) {
  let ok = false
  for (let i = 0, j = v.length - 1; i < v.length; j = i++) {
    const [xi, yi] = v[i], [xj, yj] = v[j]
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) ok = !ok
  }
  return ok
}

/** Distância do ponto ao segmento. */
function distSeg(px: number, py: number, a: number[], b: number[]) {
  const dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy || 1
  const t = Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L2))
  return Math.hypot(px - (a[0] + t * dx), py - (a[1] + t * dy))
}

/** Círculo (pessoa) x retângulo girado (móvel): distância no referencial do móvel. */
function colideMovel(px: number, py: number, it: Item, r: number) {
  const t = (-it.rotacao * Math.PI) / 180, c = Math.cos(t), s = Math.sin(t)
  const lx = (px - it.x) * c - (py - it.y) * s, ly = (px - it.x) * s + (py - it.y) * c
  const qx = Math.max(Math.abs(lx) - it.largura / 2, 0), qy = Math.max(Math.abs(ly) - it.profundidade / 2, 0)
  return Math.hypot(qx, qy) < r
}

export function podeFicar(x: number, y: number, planta: Planta, itens: Item[]) {
  const v = planta.vertices
  if (!dentro(x, y, v)) return false
  for (let i = 0; i < v.length; i++) if (distSeg(x, y, v[i], v[(i + 1) % v.length]) < RAIO) return false
  return !itens.some(it => it.forma !== 'TAPETE' && colideMovel(x, y, it, RAIO))
}

// ---- texturas geradas (nada baixado da internet) -----------------------------------------------------------------

function ruido(seed: number) { let s = seed; return () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646 } }

/** Textura do piso; `tamanho` = metros que uma repetição cobre. */
function texturaPiso(tipo: string): { tex: any; tamanho: number; rugosidade: number } {
  const c = document.createElement('canvas'); c.width = c.height = 512
  const g = c.getContext('2d')!, rnd = ruido(7)
  let tamanho = 1.2, rugosidade = 0.7
  if (tipo.startsWith('MADEIRA')) {
    const base = tipo === 'MADEIRA_CLARA' ? [201, 169, 127] : [107, 74, 51]
    const tabuas = 6, h = 512 / tabuas  // tábuas de 20 cm em 1,2 m
    for (let i = 0; i < tabuas; i++) {
      const desloc = rnd() * 512, tom = 0.85 + rnd() * 0.25
      for (let k = 0; k < 2; k++) {
        const x0 = (desloc + k * 512) % 1024 - 512
        g.fillStyle = `rgb(${base.map(b => Math.min(255, b * tom)).join(',')})`
        g.fillRect(x0, i * h, 512, h)
      }
      for (let f = 0; f < 40; f++) {  // veios
        g.strokeStyle = `rgba(60,35,15,${0.04 + rnd() * 0.06})`; g.lineWidth = 1 + rnd() * 2
        const y = i * h + rnd() * h; g.beginPath(); g.moveTo(0, y)
        for (let x = 0; x <= 512; x += 32) g.lineTo(x, y + Math.sin(x / 40 + f) * 2)
        g.stroke()
      }
      g.fillStyle = 'rgba(40,25,10,0.35)'; g.fillRect(0, i * h, 512, 2)
      g.fillRect(desloc % 512, i * h, 2, h)
    }
    rugosidade = 0.55
  } else if (tipo === 'PORCELANATO_CLARO') {
    tamanho = 1.2  // 2 x 1 peças de 60 x 120
    g.fillStyle = '#E4E0D8'; g.fillRect(0, 0, 512, 512)
    for (let i = 0; i < 4000; i++) { g.fillStyle = `rgba(0,0,0,${rnd() * 0.03})`; g.fillRect(rnd() * 512, rnd() * 512, 2, 2) }
    g.fillStyle = '#BDB7AC'; g.fillRect(0, 0, 512, 2); g.fillRect(0, 0, 2, 512); g.fillRect(256, 0, 2, 512)
    rugosidade = 0.25
  } else if (tipo === 'MARMORE') {
    tamanho = 1.6
    g.fillStyle = '#F0EEEA'; g.fillRect(0, 0, 512, 512)
    for (let k = 0; k < 14; k++) {
      g.strokeStyle = `rgba(120,115,110,${0.08 + rnd() * 0.18})`; g.lineWidth = 0.5 + rnd() * 2
      let x = rnd() * 512, y = 0; g.beginPath(); g.moveTo(x, y)
      while (y < 512) { x += (rnd() - 0.5) * 40; y += 10 + rnd() * 20; g.lineTo(x, y) }
      g.stroke()
    }
    rugosidade = 0.15
  } else {  // cimento queimado
    tamanho = 2
    g.fillStyle = '#A7A49E'; g.fillRect(0, 0, 512, 512)
    for (let i = 0; i < 260; i++) {
      const r = 10 + rnd() * 60, x = rnd() * 512, y = rnd() * 512
      const gr = g.createRadialGradient(x, y, 0, x, y, r)
      gr.addColorStop(0, `rgba(${rnd() > 0.5 ? '255,255,255' : '0,0,0'},${rnd() * 0.06})`); gr.addColorStop(1, 'rgba(0,0,0,0)')
      g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r)
    }
    rugosidade = 0.8
  }
  const tex = new THREE.CanvasTexture(c)
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping
  tex.colorSpace = THREE.SRGBColorSpace
  tex.anisotropy = 8
  return { tex, tamanho, rugosidade }
}

// ---- móveis a partir da forma e das medidas ----------------------------------------------------------------------

function caixa(w: number, h: number, d: number, cor: string, x = 0, y = 0, z = 0, rug = 0.8) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color: cor, roughness: rug }))
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true
  return m
}

const clarear = (cor: string, f: number) => { const c = new THREE.Color(cor); c.lerp(new THREE.Color('#ffffff'), f); return '#' + c.getHexString() }
const escurecer = (cor: string, f: number) => { const c = new THREE.Color(cor); c.lerp(new THREE.Color('#000000'), f); return '#' + c.getHexString() }

/** Móvel no referencial local: largura em x, profundidade em z (frente para +z), altura em y a partir do piso. */
export function movel(it: Item) {
  const g = new THREE.Group(), w = it.largura, d = it.profundidade, h = it.altura, cor = it.cor || '#8C7B6B'
  const perna = (x: number, z: number, alt: number, esp = 0.04) => g.add(caixa(esp, alt, esp, escurecer(cor, 0.5), x, alt / 2, z, 0.5))
  switch (it.forma) {
    case 'SOFA': case 'POLTRONA': {
      const braco = it.forma === 'SOFA' ? 0.18 : 0.14, assento = 0.44
      g.add(caixa(w, 0.12, d, escurecer(cor, 0.35), 0, 0.06, 0))
      g.add(caixa(w - 2 * braco, assento - 0.12, d * 0.72, clarear(cor, 0.08), 0, 0.12 + (assento - 0.12) / 2, d * 0.14))
      g.add(caixa(w, h - 0.12, d * 0.24, cor, 0, 0.12 + (h - 0.12) / 2, -d / 2 + d * 0.12))
      for (const s of [-1, 1]) g.add(caixa(braco, 0.62, d, cor, s * (w / 2 - braco / 2), 0.12 + 0.31, 0))
      const lugares = it.forma === 'SOFA' ? Math.max(2, Math.round((w - 2 * braco) / 0.62)) : 1
      for (let i = 0; i < lugares; i++) {  // almofadas do encosto
        const lw = (w - 2 * braco) / lugares
        g.add(caixa(lw - 0.03, 0.42, 0.14, clarear(cor, 0.12), -w / 2 + braco + lw * (i + 0.5), assento + 0.22, -d / 2 + d * 0.3))
      }
      break
    }
    case 'MESA': {
      g.add(caixa(w, 0.04, d, cor, 0, h - 0.02, 0, 0.45))
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) perna(sx * (w / 2 - 0.06), sz * (d / 2 - 0.06), h - 0.04, 0.05)
      break
    }
    case 'CADEIRA': {
      g.add(caixa(w, 0.06, d, cor, 0, 0.45, 0))
      g.add(caixa(w, h - 0.48, 0.05, cor, 0, 0.48 + (h - 0.48) / 2, -d / 2 + 0.025))
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) perna(sx * (w / 2 - 0.04), sz * (d / 2 - 0.04), 0.42, 0.035)
      break
    }
    case 'ARMARIO': {
      g.add(caixa(w, h, d, cor, 0, h / 2, 0, 0.6))
      const portas = Math.max(1, Math.round(w / 0.45))
      for (let i = 1; i < portas; i++) g.add(caixa(0.006, h - 0.04, 0.004, escurecer(cor, 0.45), -w / 2 + (w * i) / portas, h / 2, d / 2 + 0.002))
      for (let k = 1; k <= 4; k++) g.add(caixa(w - 0.04, 0.006, 0.004, escurecer(cor, 0.3), 0, (h * k) / 5, d / 2 + 0.002))
      break
    }
    case 'APARADOR': {
      const pe = 0.14
      g.add(caixa(w, h - pe, d, cor, 0, pe + (h - pe) / 2, 0, 0.35))
      for (let i = 1; i < 3; i++) g.add(caixa(0.006, h - pe - 0.04, 0.004, escurecer(cor, 0.2), -w / 2 + (w * i) / 3, pe + (h - pe) / 2, d / 2 + 0.002))
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) perna(sx * (w / 2 - 0.05), sz * (d / 2 - 0.05), pe, 0.03)
      break
    }
    case 'CAMA': {
      g.add(caixa(w, 0.3, d, escurecer(cor, 0.2), 0, 0.15, 0))
      g.add(caixa(w - 0.06, 0.24, d - 0.12, '#F4F1EA', 0, 0.42, 0.04))
      g.add(caixa(w + 0.04, h, 0.08, cor, 0, h / 2, -d / 2 + 0.04))
      break
    }
    case 'TAPETE': {
      g.add(caixa(w, Math.max(h, 0.008), d, cor, 0, Math.max(h, 0.008) / 2, 0, 1))
      break
    }
    case 'LUMINARIA': {
      const metal = new THREE.MeshStandardMaterial({ color: cor, roughness: 0.35, metalness: 0.6 })
      const base = new THREE.Mesh(new THREE.CylinderGeometry(w * 0.4, w * 0.45, 0.03, 32), metal); base.position.y = 0.015; g.add(base)
      const haste = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, h - 0.3, 12), metal); haste.position.y = (h - 0.3) / 2; g.add(haste)
      const cupula = new THREE.Mesh(new THREE.CylinderGeometry(w * 0.3, w * 0.5, 0.32, 32, 1, true),
        new THREE.MeshStandardMaterial({ color: '#F3EBDD', roughness: 0.9, side: THREE.DoubleSide, emissive: '#FFE7B8', emissiveIntensity: 0.6 }))
      cupula.position.y = h - 0.16; g.add(cupula)
      const luz = new THREE.PointLight('#FFE2B0', 1.2, 4, 2); luz.position.y = h - 0.2; g.add(luz)
      break
    }
    default:
      g.add(caixa(w, h, d, cor, 0, h / 2, 0))
  }
  g.position.set(it.x, 0, it.y)
  g.rotation.y = (-it.rotacao * Math.PI) / 180
  g.userData.itemId = it.id
  g.traverse((o: any) => { o.userData.itemId = it.id })
  return g
}

// ---- visualizador -----------------------------------------------------------------------------------------------

export class Visualizador {
  renderer: any; cena: any; camera: any; orbita: any; raiz: any
  modo: 'ORBITA' | 'CAMINHAR' = 'ORBITA'
  planta: Planta | null = null; itens: Item[] = []; teto: any = null; paredes: any[] = []
  camadas = { captura: true, arq: true, movel: true }
  private splat: any = null; private splatChave = ''; private spark: any = null
  /** Quem baixa o .glb do produto (com a credencial do usuário); sem ele os móveis ficam no desenho pela forma. */
  obterModelo?: (produtoId: number) => Promise<ArrayBuffer>
  private modelos = new Map<string, Promise<any>>()
  aoSelecionar?: (id: number | null) => void
  private teclas = new Set<string>(); private yaw = 0; private pitch = 0; private arrastando = false; private ultimo = [0, 0]
  private pos = { x: 0, y: 0 }; private quadro = 0; private parar = false; private relogio = new THREE.Timer()
  private selecao: any = null

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFShadowMap  // a three.js 0.18x removeu a PCFSoft (caía nesta com aviso)
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    host.appendChild(this.renderer.domElement)
    this.cena = new THREE.Scene()
    this.cena.background = new THREE.Color('#E9E6DF')
    this.camera = new THREE.PerspectiveCamera(55, 1, 0.05, 200)
    this.orbita = new OrbitControls(this.camera, this.renderer.domElement)
    this.orbita.enableDamping = true
    this.orbita.maxPolarAngle = Math.PI * 0.49
    this.cena.add(new THREE.HemisphereLight('#FFFFFF', '#B5AA98', 0.9))
    this.cena.add(new THREE.AmbientLight('#FFFFFF', 0.35))
    const sol = new THREE.DirectionalLight('#FFF6E8', 1.6)
    sol.position.set(6, 9, 4); sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048)
    Object.assign(sol.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 }); sol.shadow.bias = -0.0005
    this.cena.add(sol)
    this.raiz = new THREE.Group(); this.cena.add(this.raiz)
    const el = this.renderer.domElement
    el.addEventListener('pointerdown', this.onDown); el.addEventListener('pointermove', this.onMove)
    el.addEventListener('pointerup', this.onUp); el.style.touchAction = 'none'
    window.addEventListener('keydown', this.onKey); window.addEventListener('keyup', this.onKeyUp)
    this.ajustar(); this.laco()
  }

  ajustar = () => {
    const w = this.host.clientWidth || 600, h = this.host.clientHeight || 400
    this.renderer.setSize(w, h); this.camera.aspect = w / h; this.camera.updateProjectionMatrix()
  }

  /** Reconstrói a cena inteira a partir da planta, dos materiais e dos itens. */
  montar(planta: Planta, materiais: Materiais, itens: Item[], selecionado: number | null) {
    this.planta = planta; this.itens = itens; this.paredes = []
    while (this.raiz.children.length) this.raiz.remove(this.raiz.children[0])
    const v = planta.vertices, H = planta.pe_direito
    // piso: triangulação do polígono, UV em metros
    const contorno = v.map(p => new THREE.Vector2(p[0], p[1]))
    const tri = THREE.ShapeUtils.triangulateShape(contorno, [])
    const piso = texturaPiso(materiais.piso)
    const pos: number[] = [], uv: number[] = []
    for (const t of tri) for (const k of (areaAssinada(v) > 0 ? [t[0], t[2], t[1]] : t)) {
      pos.push(v[k][0], 0, v[k][1]); uv.push(v[k][0] / piso.tamanho, v[k][1] / piso.tamanho)
    }
    const gp = new THREE.BufferGeometry()
    gp.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); gp.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
    gp.computeVertexNormals()
    const mPiso = new THREE.Mesh(gp, new THREE.MeshStandardMaterial({ map: piso.tex, roughness: piso.rugosidade, side: THREE.DoubleSide }))
    mPiso.receiveShadow = true; mPiso.userData.camada = 'arq'; this.raiz.add(mPiso)
    // teto (só aparece caminhando)
    const gt = gp.clone(); gt.translate(0, H, 0)
    this.teto = new THREE.Mesh(gt, new THREE.MeshStandardMaterial({ color: materiais.teto || '#FFFFFF', side: THREE.DoubleSide, roughness: 0.95 }))
    this.teto.visible = this.modo === 'CAMINHAR'; this.raiz.add(this.teto)
    // paredes com recortes
    for (let i = 0; i < v.length; i++) {
      const a = v[i], b = v[(i + 1) % v.length], L = comprimento(a, b)
      const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, [nx, ny] = normalInterna(v, i)
      const cor = materiais.paredes_cor?.[String(i)] || materiais.paredes || '#EEE9E0'
      const mat = new THREE.MeshStandardMaterial({ color: cor, roughness: 0.92 })
      const grupo = new THREE.Group()
      grupo.userData = { parede: i, cx: a[0] + ux * L / 2, cz: a[1] + uy * L / 2, nx, ny }
      grupo.userData.camada = 'arq'; this.raiz.add(grupo); this.paredes.push(grupo)
      const pecas: [number, number, number, number][] = []  // [início, fim, base, topo] ao longo da parede
      const abs = planta.aberturas.filter(o => o.parede === i).sort((p, q) => p.inicio - q.inicio)
      let cursor = -ESPESSURA  // estende nas pontas para fechar os cantos por fora
      for (const o of abs) {
        if (o.inicio > cursor) pecas.push([cursor, o.inicio, 0, H])
        if (o.peitoril > 0) pecas.push([o.inicio, o.inicio + o.largura, 0, o.peitoril])
        if (o.peitoril + o.altura < H) pecas.push([o.inicio, o.inicio + o.largura, o.peitoril + o.altura, H])
        cursor = o.inicio + o.largura
        grupo.add(o.tipo === 'JANELA' ? this.janela(a, ux, uy, nx, ny, o) : this.porta(a, ux, uy, nx, ny, o))
      }
      if (cursor < L + ESPESSURA) pecas.push([cursor, L + ESPESSURA, 0, H])
      for (const [s0, s1, y0, y1] of pecas) {
        const m = new THREE.Mesh(new THREE.BoxGeometry(s1 - s0, y1 - y0, ESPESSURA), mat)
        const c = (s0 + s1) / 2
        m.position.set(a[0] + ux * c - nx * ESPESSURA / 2, (y0 + y1) / 2, a[1] + uy * c - ny * ESPESSURA / 2)
        m.rotation.y = Math.atan2(-uy, ux); m.castShadow = true; m.receiveShadow = true
        grupo.add(m)
      }
      // rodapé
      const rod = new THREE.Mesh(new THREE.BoxGeometry(L, 0.08, 0.012), new THREE.MeshStandardMaterial({ color: '#F7F5F0', roughness: 0.6 }))
      rod.position.set(a[0] + ux * L / 2 + nx * 0.006, 0.04, a[1] + uy * L / 2 + ny * 0.006); rod.rotation.y = Math.atan2(-uy, ux)
      grupo.add(rod)
    }
    for (const it of itens) { const m = movel(it); m.userData.camada = 'movel'; this.raiz.add(m); if (it.modelo) this.vestir(m, it) }
    // luz de teto no centro do ambiente (sem ela, caminhando com o teto, a sala fica escura)
    const cx = v.reduce((s, p) => s + p[0], 0) / v.length, cz = v.reduce((s, p) => s + p[1], 0) / v.length
    const luz = new THREE.PointLight('#FFF3E0', 1.4, 0, 1.6); luz.position.set(cx, H - 0.25, cz); this.raiz.add(luz)
    this.aplicarCamadas()
    this.selecionar(selecionado)
    if (this.splat) this.agendarRecorte()  // a planta pode ter mudado (calibração)
  }

  private porta(a: number[], ux: number, uy: number, nx: number, ny: number, o: Abertura) {
    const g = new THREE.Group(), madeira = new THREE.MeshStandardMaterial({ color: '#E7E1D6', roughness: 0.5 })
    const folha = new THREE.Mesh(new THREE.BoxGeometry(o.largura - 0.02, o.altura - 0.01, 0.035), madeira)
    // folha aberta a ~70° para dentro, girando na dobradiça do início da abertura
    const ang = 1.2, dob = [a[0] + ux * o.inicio, a[1] + uy * o.inicio]
    const dx = ux * Math.cos(ang) + nx * Math.sin(ang), dy = uy * Math.cos(ang) + ny * Math.sin(ang)
    folha.position.set(dob[0] + dx * (o.largura / 2), o.altura / 2, dob[1] + dy * (o.largura / 2))
    folha.rotation.y = Math.atan2(-dy, dx); folha.castShadow = true; g.add(folha)
    const mac = new THREE.Mesh(new THREE.SphereGeometry(0.025, 16, 16), new THREE.MeshStandardMaterial({ color: '#B08D57', metalness: 0.8, roughness: 0.3 }))
    mac.position.set(dob[0] + dx * (o.largura - 0.08), 1.05, dob[1] + dy * (o.largura - 0.08)); g.add(mac)
    return g
  }

  private janela(a: number[], ux: number, uy: number, nx: number, ny: number, o: Abertura) {
    const g = new THREE.Group(), c = o.inicio + o.largura / 2
    const vidro = new THREE.Mesh(new THREE.PlaneGeometry(o.largura, o.altura),
      new THREE.MeshStandardMaterial({ color: '#CFE3EE', transparent: true, opacity: 0.35, roughness: 0.05, metalness: 0.1, side: THREE.DoubleSide }))
    vidro.position.set(a[0] + ux * c - nx * ESPESSURA / 2, o.peitoril + o.altura / 2, a[1] + uy * c - ny * ESPESSURA / 2)
    vidro.rotation.y = Math.atan2(-uy, ux); g.add(vidro)
    const quadro = new THREE.MeshStandardMaterial({ color: '#3A3936', roughness: 0.4, metalness: 0.5 })
    for (const [w, h, x, y] of [[o.largura, 0.04, c, o.peitoril + 0.02], [o.largura, 0.04, c, o.peitoril + o.altura - 0.02],
      [0.04, o.altura, o.inicio + 0.02, o.peitoril + o.altura / 2], [0.04, o.altura, o.inicio + o.largura - 0.02, o.peitoril + o.altura / 2],
      [0.03, o.altura, c, o.peitoril + o.altura / 2]] as number[][]) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.05), quadro)
      m.position.set(a[0] + ux * x - nx * ESPESSURA / 2, y, a[1] + uy * x - ny * ESPESSURA / 2); m.rotation.y = Math.atan2(-uy, ux); g.add(m)
    }
    return g
  }

  /** Troca o desenho do móvel pelo modelo 3D real do produto, quando ele existe. Cada modelo é baixado uma vez
   *  por tela (cache pelo nome do arquivo, que muda quando o modelo é trocado) e clonado para cada item. */
  private vestir(g: any, it: Item) {
    if (!this.obterModelo || !it.produto_id || !it.modelo) return
    let p = this.modelos.get(it.modelo)
    if (!p) {
      p = this.obterModelo(it.produto_id).then(lerGlb)
      p.catch(() => this.modelos.delete(it.modelo!))
      this.modelos.set(it.modelo, p)
    }
    p.then(cena => {
      if (!g.parent || this.parar) return  // a cena foi remontada enquanto baixava
      const vestido = encaixar(cena.clone(true), it.largura, it.altura, it.profundidade)
      for (const filho of [...g.children]) if (!filho.isLight) g.remove(filho)
      g.add(vestido)
      g.traverse((o: any) => { o.userData.itemId = it.id })
      if (this.selecao) this.selecao.update?.()
    }).catch(() => undefined)  // sem o modelo, fica o desenho pela forma
  }

  aplicarCamadas() {
    for (const o of this.raiz.children) if (o.userData.camada) o.visible = (this.camadas as any)[o.userData.camada]
    if (this.teto) this.teto.visible = this.modo === 'CAMINHAR' && this.camadas.arq
    if (this.splat) this.splat.visible = this.camadas.captura
  }

  /** Reconstrução fotográfica (Gaussian Splatting) na mesma cena da planta, com o alinhamento salvo no ERP.
   *  Renderizada pelo Spark (World Labs, MIT), que lê .ply e o .spz compactado (~12x menor). `chave` identifica a
   *  captura (id + arquivo) para não remontar quando só o alinhamento muda. */
  async carregarCaptura(bytes: ArrayBuffer, formato: 'ply' | 'spz', chave: string, al: { escala: number; rotacao: number[]; posicao: number[] }) {
    if (this.splat && this.splatChave !== chave) { this.cena.remove(this.splat); this.splat.dispose?.(); this.splat = null; this.opacidadeOriginal = null }
    if (!this.spark) { this.spark = new SparkRenderer({ renderer: this.renderer }); this.cena.add(this.spark) }
    if (!this.splat) {
      const malha = new SplatMesh({ fileBytes: new Uint8Array(bytes), fileType: formato, fileName: `captura.${formato}` })
      await malha.initialized
      if (this.parar) { malha.dispose?.(); return }
      this.splat = malha; this.splatChave = chave
      this.cena.add(malha)
    }
    this.alinhar(al)
    this.aplicarCamadas()
  }

  alinhar(al: { escala: number; rotacao: number[]; posicao: number[] }) {
    if (!this.splat) return
    const r = al.rotacao.map(g => (g * Math.PI) / 180)
    this.splat.rotation.set(r[0], r[1], r[2], 'YXZ')
    this.splat.scale.setScalar(al.escala)
    this.splat.position.set(al.posicao[0], al.posicao[1], al.posicao[2])
    this.agendarRecorte()
  }

  /** Recorte pela planta: a reconstrução traz tudo o que as fotos viram (o lado de fora pela janela, o teto, o fundo)
   *  e manchas soltas onde poucas fotos chegaram. Com o recorte ligado, só aparece o que fica dentro das paredes
   *  (com 12 cm de folga, para não comer as próprias paredes) e entre o piso e o teto. O original fica guardado. */
  recorte = true
  private paredesCortadas = ''
  private opacidadeOriginal: Float32Array | null = null
  private temporizadorRecorte = 0
  agendarRecorte() {
    clearTimeout(this.temporizadorRecorte)
    this.temporizadorRecorte = window.setTimeout(() => this.recortar(), 120)  // os controles de alinhamento disparam em rajada
  }
  private recortar() {
    const fonte = this.splat?.packedSplats
    if (!fonte?.setSplat || !this.planta) return
    const v = this.planta.vertices, H = this.planta.pe_direito, FOLGA = 0.12
    this.splat.updateMatrixWorld(true)
    const m = this.splat.matrixWorld, p = new THREE.Vector3()
    if (!this.opacidadeOriginal) {
      const orig = new Float32Array(fonte.numSplats)
      fonte.forEachSplat((i: number, _c: any, _s: any, _q: any, op: number) => { orig[i] = op })
      this.opacidadeOriginal = orig
    }
    const orig = this.opacidadeOriginal
    const xs = v.map(q => q[0]), ys = v.map(q => q[1])
    const x0 = Math.min(...xs) - FOLGA, x1 = Math.max(...xs) + FOLGA, z0 = Math.min(...ys) - FOLGA, z1 = Math.max(...ys) + FOLGA
    const dentroDaSala = (x: number, z: number) => {
      if (x < x0 || x > x1 || z < z0 || z > z1) return false
      if (dentro(x, z, v)) return true
      for (let i = 0; i < v.length; i++) if (distSeg(x, z, v[i], v[(i + 1) % v.length]) <= FOLGA) return true
      return false
    }
    // vista de fora (maquete de corte): a captura foi feita para ser vista por dentro; pelo avesso, teto e paredes
    // viram borrão. Então sai o teto e a faixa junto das paredes que estão do lado da câmera (as mesmas que somem)
    const corte = this.recorte && this.modo === 'ORBITA'
    const FAIXA = 0.35, TETO = H - 0.2
    const cortes = corte ? this.paredesCortadas.split(',').filter(Boolean).map(Number).map(i => {
      const a = v[i], b = v[(i + 1) % v.length], L = comprimento(a, b) || 1
      return { a, ux: (b[0] - a[0]) / L, uy: (b[1] - a[1]) / L, L, n: normalInterna(v, i) }
    }) : []
    const naFaixa = (x: number, z: number) => cortes.some(w => {
      const dx = x - w.a[0], dz = z - w.a[1], t = dx * w.ux + dz * w.uy, dentroDaParede = dx * w.n[0] + dz * w.n[1]
      return t > -FOLGA && t < w.L + FOLGA && dentroDaParede < FAIXA
    })
    let mudou = false
    fonte.forEachSplat((i: number, c: any, s: any, q: any, op: number, cor: any) => {
      let alvo = orig[i]
      if (this.recorte) {
        p.copy(c).applyMatrix4(m)
        if (p.y < -FOLGA || p.y > H + FOLGA || !dentroDaSala(p.x, p.z)) alvo = 0
        else if (corte && (p.y > TETO || naFaixa(p.x, p.z))) alvo = 0
      }
      if (Math.abs(op - alvo) > 1e-3) { fonte.setSplat(i, c, s, q, alvo, cor); mudou = true }
    })
    if (mudou) { fonte.needsUpdate = true; this.splat.updateVersion?.() }
  }

  selecionar(id: number | null) {
    if (this.selecao) { this.cena.remove(this.selecao); this.selecao = null }
    if (id == null) return
    const g = this.raiz.children.find((o: any) => o.userData.itemId === id && o.isGroup)
    if (g) { this.selecao = new THREE.BoxHelper(g, '#C9A227'); this.cena.add(this.selecao) }
  }

  enquadrar() {
    if (!this.planta) return
    const v = this.planta.vertices, xs = v.map(p => p[0]), ys = v.map(p => p[1])
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cz = (Math.min(...ys) + Math.max(...ys)) / 2
    // tela estreita (celular em pé) pede a câmera mais longe para caber a sala inteira
    const tam = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) * Math.max(1, 1.15 / this.camera.aspect)
    this.camera.position.set(cx + tam * 0.9, tam * 1.1, cz + tam * 1.15)
    this.orbita.target.set(cx, 0.6, cz); this.orbita.update()
  }

  definirModo(m: 'ORBITA' | 'CAMINHAR') {
    this.modo = m
    this.paredesCortadas = ''
    if (this.splat) this.agendarRecorte()  // por dentro a captura volta inteira (teto e paredes)
    if (this.teto) this.teto.visible = m === 'CAMINHAR' && this.camadas.arq
    this.orbita.enabled = m === 'ORBITA'
    if (m === 'CAMINHAR' && this.planta) {
      // começa perto da porta (ou no centro), olhando para dentro
      const v = this.planta.vertices, porta = this.planta.aberturas.find(o => o.tipo === 'PORTA')
      let x = v.reduce((s, p) => s + p[0], 0) / v.length, y = v.reduce((s, p) => s + p[1], 0) / v.length
      if (porta) {
        const a = v[porta.parede], b = v[(porta.parede + 1) % v.length], L = comprimento(a, b), [nx, ny] = normalInterna(v, porta.parede)
        const c = porta.inicio + porta.largura / 2, px = a[0] + (b[0] - a[0]) / L * c + nx * 1.2, py = a[1] + (b[1] - a[1]) / L * c + ny * 1.2
        if (podeFicar(px, py, this.planta, this.itens)) { x = px; y = py }
        this.yaw = Math.atan2(nx, -ny)
      }
      this.pos = { x, y }; this.pitch = 0
    } else this.enquadrar()
  }

  /** Movimento em primeira pessoa: frente/trás e lados, com colisão (paredes e móveis; o tapete não conta). */
  andar(frente: number, lado: number, dt = 1 / 60) {
    if (!this.planta) return
    const vel = 1.4 * dt, fx = Math.sin(this.yaw), fy = -Math.cos(this.yaw)
    const dx = (fx * frente - fy * lado) * vel, dy = (fy * frente + fx * lado) * vel
    // tenta o passo inteiro; se bater, desliza ao longo de um dos eixos
    for (const [mx, my] of [[dx, dy], [dx, 0], [0, dy]]) {
      if (podeFicar(this.pos.x + mx, this.pos.y + my, this.planta, this.itens)) { this.pos.x += mx; this.pos.y += my; break }
    }
  }

  girar(dYaw: number, dPitch = 0) { this.yaw += dYaw; this.pitch = Math.max(-1.2, Math.min(1.2, this.pitch + dPitch)) }

  private onDown = (e: PointerEvent) => {
    this.arrastando = true; this.ultimo = [e.clientX, e.clientY]; (e.target as any).setPointerCapture?.(e.pointerId)
    ;(this as any).inicio = [e.clientX, e.clientY]
  }
  private onMove = (e: PointerEvent) => {
    if (!this.arrastando || this.modo !== 'CAMINHAR') return
    this.girar((e.clientX - this.ultimo[0]) * 0.005, -(e.clientY - this.ultimo[1]) * 0.004)
    this.ultimo = [e.clientX, e.clientY]
  }
  private onUp = (e: PointerEvent) => {
    this.arrastando = false
    const ini = (this as any).inicio || [0, 0]
    if (Math.hypot(e.clientX - ini[0], e.clientY - ini[1]) > 5) return  // foi arrasto, não clique
    const r = this.renderer.domElement.getBoundingClientRect()
    const ray = new THREE.Raycaster()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), this.camera)
    const hit = ray.intersectObjects(this.raiz.children, true).find((h: any) => h.object.userData.itemId != null)
    this.aoSelecionar?.(hit ? hit.object.userData.itemId : null)
  }
  private onKey = (e: KeyboardEvent) => { if (this.modo === 'CAMINHAR' && !(e.target as HTMLElement)?.closest?.('input,select,textarea')) this.teclas.add(e.key.toLowerCase()) }
  private onKeyUp = (e: KeyboardEvent) => { this.teclas.delete(e.key.toLowerCase()) }

  private laco = () => {
    if (this.parar) return
    this.quadro = requestAnimationFrame(this.laco)
    this.relogio.update()
    const dt = Math.min(this.relogio.getDelta(), 0.05)
    if (this.modo === 'CAMINHAR') {
      const t = this.teclas
      const f = (t.has('w') || t.has('arrowup') ? 1 : 0) - (t.has('s') || t.has('arrowdown') ? 1 : 0)
      const l = (t.has('d') ? 1 : 0) - (t.has('a') ? 1 : 0)
      if (t.has('arrowleft')) this.girar(-1.6 * dt)  // yaw crescente = virar à direita
      if (t.has('arrowright')) this.girar(1.6 * dt)
      if (f || l) this.andar(f, l, dt)
      this.camera.position.set(this.pos.x, OLHOS, this.pos.y)
      const cp = Math.cos(this.pitch)
      this.camera.lookAt(this.pos.x + Math.sin(this.yaw) * cp, OLHOS + Math.sin(this.pitch), this.pos.y - Math.cos(this.yaw) * cp)
    } else {
      this.orbita.update()
      // corte automático: esconde a parede que fica entre a câmera e o interior (maquete de corte)
      const cam = this.camera.position
      let cortadas = ''
      for (const g of this.paredes) {
        const d = g.userData, fora = d.nx * (cam.x - d.cx) + d.ny * (cam.z - d.cz) <= -0.05
        g.visible = this.camadas.arq && !fora
        if (fora) cortadas += `${d.parede},`
      }
      // a captura entra no mesmo corte: quando muda o lado de onde se olha, recorta de novo
      if (cortadas !== this.paredesCortadas) { this.paredesCortadas = cortadas; if (this.splat) this.agendarRecorte() }
    }
    if (this.modo === 'CAMINHAR') for (const g of this.paredes) g.visible = this.camadas.arq
    if (this.selecao) this.selecao.update()
    this.renderer.render(this.cena, this.camera)
  }

  imagem(): string { this.renderer.render(this.cena, this.camera); return this.renderer.domElement.toDataURL('image/jpeg', 0.92) }

  destruir() {
    this.parar = true; cancelAnimationFrame(this.quadro); clearTimeout(this.temporizadorRecorte)
    window.removeEventListener('keydown', this.onKey); window.removeEventListener('keyup', this.onKeyUp)
    this.splat?.dispose?.(); this.spark?.dispose?.(); this.orbita.dispose(); this.renderer.dispose(); this.renderer.domElement.remove()
  }
}

// ---- vitrine 360° do produto ----------------------------------------------------------------------------------------

/** Mostra um produto sozinho, girando devagar (arrastar gira à mão, a roda aproxima). Usa as medidas da ficha. */
export class Vitrine {
  private renderer: any; private cena: any; private camera: any; private orbita: any; private atual: any = null
  private quadro = 0; private parar = false

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.shadowMap.enabled = true
    host.appendChild(this.renderer.domElement)
    this.cena = new THREE.Scene(); this.cena.background = new THREE.Color('#F4F1EA')
    this.cena.add(new THREE.HemisphereLight('#FFFFFF', '#B5AA98', 1.1))
    const sol = new THREE.DirectionalLight('#FFF6E8', 1.8); sol.position.set(3, 5, 4); sol.castShadow = true; this.cena.add(sol)
    const piso = new THREE.Mesh(new THREE.CircleGeometry(3, 64), new THREE.ShadowMaterial({ opacity: 0.18 }))
    piso.rotation.x = -Math.PI / 2; piso.receiveShadow = true; this.cena.add(piso)
    this.camera = new THREE.PerspectiveCamera(35, 1, 0.01, 100)
    this.orbita = new OrbitControls(this.camera, this.renderer.domElement)
    this.orbita.enableDamping = true; this.orbita.autoRotate = true; this.orbita.autoRotateSpeed = 1.6
    this.orbita.maxPolarAngle = Math.PI * 0.495; this.orbita.enablePan = false
    this.ajustar()
    const laco = () => { if (this.parar) return; this.quadro = requestAnimationFrame(laco); this.orbita.update(); this.renderer.render(this.cena, this.camera) }
    laco()
  }

  ajustar() {
    const w = this.host.clientWidth || 300, h = this.host.clientHeight || 260
    this.renderer.setSize(w, h); this.camera.aspect = w / h; this.camera.updateProjectionMatrix()
  }

  mostrar(modelo: any, w: number, h: number, d: number) {
    if (this.atual) this.cena.remove(this.atual)
    this.atual = encaixar(modelo, w, h, d); this.cena.add(this.atual)
    const r = Math.max(w, h, d)
    this.camera.position.set(r * 1.35, h * 0.9 + r * 0.45, r * 1.75)
    this.orbita.target.set(0, h * 0.45, 0); this.orbita.minDistance = r * 0.6; this.orbita.maxDistance = r * 5; this.orbita.update()
  }

  destruir() { this.parar = true; cancelAnimationFrame(this.quadro); this.orbita.dispose(); this.renderer.dispose(); this.renderer.domElement.remove() }
}
