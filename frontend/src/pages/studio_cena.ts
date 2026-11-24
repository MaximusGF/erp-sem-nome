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
export type Selecao = { chave: string; componente?: string } | null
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
}
export const ROTULO_SLOT: Record<string, string> = {
  principal: 'Principal', tecido: 'Tecido', madeira: 'Madeira', metal: 'Metal', vidro: 'Vidro', pedra: 'Pedra', inox: 'Inox',
  plastico: 'Plástico', borracha: 'Borracha', laca: 'Laca', luz: 'Luz', piso: 'Piso', paredes: 'Paredes',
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
export const NOMES_MODELOS = Object.fromEntries(Object.entries(MODELOS).map(([k, [n]]) => [k, n]))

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
    const sol = new THREE.DirectionalLight('#FFF6E8', 1.5); sol.position.set(8, 12, 6); sol.castShadow = true
    sol.shadow.mapSize.set(2048, 2048); Object.assign(sol.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15 })
    this.cena.add(sol)
    const grade = new THREE.GridHelper(40, 40, '#C9C2B4', '#DDD7CC'); grade.userData.fixo = true; this.cena.add(grade)
    this.raiz = new THREE.Group(); this.cena.add(this.raiz)
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.02, 400)
    this.camera.position.set(6, 7, 9)
    this.orbita = new OrbitControls(this.camera, this.renderer.domElement); this.orbita.enableDamping = true
    this.alcas = new TransformControls(this.camera, this.renderer.domElement)
    this.alcas.addEventListener('dragging-changed', (e: any) => {
      this.orbita.enabled = !e.value
      if (e.value) this.arrastou = true
      else this.soltou()
    })
    this.cena.add(this.alcas.getHelper ? this.alcas.getHelper() : this.alcas)
    this.renderer.domElement.addEventListener('pointerdown', this.aoApertar)
    this.renderer.domElement.addEventListener('pointerup', this.aoClicar)
    this.renderer.domElement.addEventListener('dblclick', this.aoDuploClique)
    this.ajustar()
    const laco = () => { if (this.parar) return; this.quadro = requestAnimationFrame(laco); this.orbita.update(); this.cortarParedes(); this.realce?.update?.(); this.renderer.render(this.cena, this.camera) }
    laco()
  }

  /** "maquete": esconde as paredes entre a câmera e o ambiente, para ver e mexer no que está dentro */
  cortar = true
  private paredes: any[] = []
  private cortarParedes() {
    const n = new THREE.Vector3(), p = new THREE.Vector3(), q = new THREE.Quaternion()
    for (const m of this.paredes) {
      if (!this.cortar) { m.visible = true; continue }
      m.getWorldPosition(p); m.parent.getWorldQuaternion(q)
      n.copy(m.userData.normal).applyQuaternion(q)
      m.visible = n.dot(p.sub(this.camera.position).negate()) <= 0
    }
  }

  ajustar() {
    const w = this.host.clientWidth || 800, h = this.host.clientHeight || 500
    this.renderer.setSize(w, h); this.camera.aspect = w / h; this.camera.updateProjectionMatrix()
  }

  // monta (ou remonta) a cena inteira a partir dos nós; a seleção é preservada
  montar(nos: No[]) {
    this.alcas.detach()
    while (this.raiz.children.length) this.raiz.remove(this.raiz.children[0])
    this.objetos.clear(); this.nos.clear(); this.paredes = []
    nos.forEach(n => this.nos.set(n.chave, n))
    const filhos = new Map<string | null, No[]>()
    nos.forEach(n => { const l = filhos.get(n.pai) ?? []; l.push(n); filhos.set(n.pai, l) })
    const criar = (n: No, pai: any) => {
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
    const g = new THREE.Group(), c: number[][] = n.propriedades.contorno_mm ?? [], H = n.propriedades.pe_direito_mm ?? 2700, E = 120
    if (c.length < 3) return g
    const forma = new THREE.Shape(c.map(([x, y]) => new THREE.Vector2(x / 1000, y / 1000)))
    const piso = new THREE.Mesh(new THREE.ShapeGeometry(forma), new THREE.MeshStandardMaterial({ color: n.materiais.piso?.cor ?? '#C9A97F', roughness: 0.85 }))
    piso.rotation.x = -Math.PI / 2; piso.receiveShadow = true; piso.userData.slot = 'piso'
    g.add(piso)
    const corParede = n.materiais.paredes?.cor ?? '#EEE9E0'
    const area = c.reduce((s, p, i) => s + p[0] * c[(i + 1) % c.length][1] - c[(i + 1) % c.length][0] * p[1], 0)
    for (let i = 0; i < c.length; i++) {
      const a = c[i], b = c[(i + 1) % c.length], L = Math.hypot(b[0] - a[0], b[1] - a[1])
      const nx = (area > 0 ? 1 : -1) * (b[1] - a[1]) / L, ny = (area > 0 ? -1 : 1) * (b[0] - a[0]) / L  // normal para fora
      const m = new THREE.Mesh(new THREE.BoxGeometry(L / 1000, H / 1000, E / 1000), new THREE.MeshStandardMaterial({ color: corParede, roughness: 0.9 }))
      m.position.copy(paraCena([(a[0] + b[0]) / 2 + nx * E / 2, (a[1] + b[1]) / 2 + ny * E / 2, H / 2]))
      m.rotation.y = Math.atan2(b[1] - a[1], b[0] - a[0])
      m.castShadow = true; m.receiveShadow = true; m.userData.slot = 'paredes'; m.userData.parede = i
      m.userData.normal = new THREE.Vector3(nx, 0, -ny)  // normal para fora, já no sistema da cena
      this.paredes.push(m); g.add(m)
    }
    return g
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
    const o = this.objetos.get(s.chave)
    return s.componente ? this.componenteObj(o?.userData.corpo, s.componente) : o
  }

  selecionar(s: Selecao, avisar = true) {
    this.selecao = s
    if (this.realce) { this.cena.remove(this.realce); this.realce = null }
    const alvo = this.alvo(s), no = s ? this.nos.get(s.chave) : null
    if (alvo && no && no.tipo !== 'IMOVEL' && no.tipo !== 'PAVIMENTO') {
      this.realce = new THREE.BoxHelper(alvo, s?.componente ? '#2F7DD1' : '#C9A227'); this.cena.add(this.realce)
      if (!no.bloqueado) this.alcas.attach(alvo); else this.alcas.detach()
    } else this.alcas.detach()
    if (avisar) this.aoSelecionar?.(s)
  }

  modoAlcas(m: 'translate' | 'rotate') { this.alcas.setMode(m) }
  passo(mm: number, graus: number) { this.alcas.setTranslationSnap(mm > 0 ? mm / 1000 : null); this.alcas.setRotationSnap(graus > 0 ? THREE.MathUtils.degToRad(graus) : null) }

  private soltou() {
    const s = this.selecao, alvo = this.alvo(s)
    if (!s || !alvo || !this.arrastou) return
    this.arrastou = false
    this.aoSoltar?.(s, deCena(alvo.position), qDeCena(alvo.quaternion))
  }

  private toque = [0, 0]
  private aoApertar = (e: PointerEvent) => { this.toque = [e.clientX, e.clientY] }
  private escolher(e: MouseEvent) {
    const r = this.renderer.domElement.getBoundingClientRect()
    const ray = new THREE.Raycaster()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), this.camera)
    return ray.intersectObjects(this.raiz.children, true).find((h: any) => h.object.visible)
  }
  private noDe(o: any): string | null { while (o && !o.userData.no) o = o.parent; return o?.userData.no ?? null }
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
    const chave = this.noDe(hit.object)
    this.selecionar(chave ? { chave } : null)
  }
  private aoDuploClique = (e: MouseEvent) => {
    const hit = this.escolher(e), chave = hit ? this.noDe(hit.object) : null
    if (!chave || this.nos.get(chave)?.tipo !== 'OBJETO') return
    this.dentroDe = chave
    const comp = this.compDe(hit.object, chave)
    this.selecionar(comp ? { chave, componente: comp } : { chave })
  }
  subirNivel() {
    const s = this.selecao
    if (s?.componente) {
      const pai = s.componente.includes('/') ? s.componente.slice(0, s.componente.lastIndexOf('/')) : null
      this.selecionar(pai ? { chave: s.chave, componente: pai } : { chave: s.chave })
    } else { this.dentroDe = null; this.selecionar(null) }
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
