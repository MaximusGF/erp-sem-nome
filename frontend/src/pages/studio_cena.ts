// claude-2 — Studio: cena 3D do editor. Dados do projeto em mm com Z para cima; no three.js, metros com Y para cima:
// (x, y, z) mm → (x, z, −y) / 1000, e o quatérnio segue a mesma troca de eixos. Cada nó da árvore vira um Object3D
// aninhado no do pai. Objetos são montados por modelos com componentes nomeados (chave semântica, ex.:
// "porta-geladeira/puxador"); cada malha declara a parte de material (slot).
//
// Manipulação direta, sem alças coloridas (pedido do usuário, como nos planejadores de interiores):
//   - arrastar o objeto move pelo chão (passo da grade; perto da parede ele encosta sozinho);
//   - o anel discreto em volta do objeto gira (de 15 em 15°; Shift solta para 1°);
//   - arrastar a parede a empurra na perpendicular; a bolinha no topo da parede muda a altura;
//   - arrastar porta/janela corre ao longo da parede;
//   - dentro do objeto (duplo clique), arrastar uma porta, gaveta ou prateleira mexe a articulação; duplo clique numa
//     peça articulada abre/fecha.
// Ao soltar, um comando só por arraste. Juntas, encaixes, variantes e luzes seguem a definição que vem do servidor.
import * as THREE from '../vendor/three/three.module.js'
import { OrbitControls } from '../vendor/three/OrbitControls.js'
import { GLTFLoader } from '../vendor/three/GLTFLoader.js'

export type Junta = { tipo: 'REVOLUTA' | 'PRISMATICA'; unidade: string; min: number; max: number; padrao: number; passo?: number; rotulo?: string; requer?: Record<string, number> }
export type Definicao = {
  categoria: string; juntas: Record<string, Junta>; sockets: Record<string, any>; luzes: Record<string, any>
  variantes: Record<string, string[]>; variantes_atuais?: Record<string, string>; nomes_variantes?: Record<string, Record<string, string>>
  politica: string; comportamentos: string[]; regras?: string[]; base_mm?: number; alcance_mm?: number
}
export type No = {
  chave: string; pai: string | null; tipo: string; nome: string; ordem: number
  posicao_mm: number[]; rotacao_q: number[]; dimensoes_mm: number[] | null; modelo: string | null; produto_id: number | null
  propriedades: any; materiais: Record<string, any>; componentes: Record<string, any>; visivel: boolean; bloqueado: boolean
  definicao?: Definicao | null
}
export type Selecao = { chave: string; componente?: string; parede?: number } | null
export type Componente = { chave: string; nome: string; filhos: Componente[]; slots: string[] }

// ---- conversões ----------------------------------------------------------------------------------------------------
export const paraCena = (p: number[]) => new THREE.Vector3(p[0] / 1000, p[2] / 1000, -p[1] / 1000)
export const deCena = (v: any) => [v.x * 1000, -v.z * 1000, v.y * 1000]
export const qParaCena = (q: number[]) => new THREE.Quaternion(q[0], q[2], -q[1], q[3])
export const qDeCena = (q: any) => [q.x, -q.z, q.y, q.w]
const EIXO: Record<string, any> = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 0, -1), z: new THREE.Vector3(0, 1, 0) }
export function grausDeQ(q: number[]) {  // ângulos (X, Y, Z) em graus no sistema do projeto (Z para cima)
  const e = new THREE.Euler().setFromQuaternion(new THREE.Quaternion(q[0], q[1], q[2], q[3]), 'ZYX')
  return [e.x, e.y, e.z].map(r => THREE.MathUtils.radToDeg(r))
}
export function qDeGraus(g: number[]) {
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(...g.map(THREE.MathUtils.degToRad) as [number, number, number], 'ZYX'))
  return [q.x, q.y, q.z, q.w]
}
/** giro em torno do eixo vertical (Z do projeto), em graus, a partir de um quatérnio do projeto */
export const giroZ = (q: number[]) => grausDeQ(q)[2]
export function qGiroZ(q: number[], graus: number) {
  const r = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), THREE.MathUtils.degToRad(graus))
  const out = r.multiply(new THREE.Quaternion(q[0], q[1], q[2], q[3])).normalize()
  return [out.x, out.y, out.z, out.w].map(v => Math.round(v * 1e9) / 1e9)
}

/** temperatura de cor (K) → cor (aproximação de Tanner Helland, em sRGB, convertida para o espaço linear) */
export function corKelvin(k: number) {
  const t = k / 100
  let r: number, g: number, b: number
  if (t <= 66) { r = 255; g = 99.4708025861 * Math.log(t) - 161.1195681661; b = t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307 }
  else { r = 329.698727446 * Math.pow(t - 60, -0.1332047592); g = 288.1221695283 * Math.pow(t - 60, -0.0755148492); b = 255 }
  const c = (v: number) => Math.min(255, Math.max(0, v)) / 255
  return new THREE.Color().setRGB(c(r), c(g), c(b), THREE.SRGBColorSpace)
}
/** candela: fonte pontual ideal lm/4π; spot uniforme ideal lm/(2π(1−cos(meio ângulo))) */
export function candela(lm: number, tipo: string, angulo?: number) {
  if (tipo === 'SPOT' && angulo) return lm / (2 * Math.PI * (1 - Math.cos(THREE.MathUtils.degToRad(angulo) / 2)))
  return lm / (4 * Math.PI)
}
const ESCALA_LUZ = 0.03  // calibração da tela: candela física → intensidade que convive com o sol e o céu do editor

// ---- acabamentos (amostras prontas; "outra cor" continua possível) --------------------------------------------------
export type Acabamento = { nome: string; cor: string; rugosidade?: number; metalico?: number; transmissao?: number }
const A = (nome: string, cor: string, extra: Partial<Acabamento> = {}): Acabamento => ({ nome, cor, ...extra })
export const ACABAMENTOS: Record<string, Acabamento[]> = {
  madeira: [A('Carvalho claro', '#C8A97E'), A('Freijó', '#A47B52'), A('Nogueira', '#6E4A2F'), A('Ébano', '#2E2420'), A('Pinus', '#D8BF8F'), A('Cumaru', '#8A5A3A')],
  tecido: [A('Linho cru', '#DCD3C2'), A('Areia', '#CDBFA6'), A('Cinza claro', '#BDBAB5'), A('Grafite', '#4A4A48'), A('Verde musgo', '#6B7356'), A('Terracota', '#A9634A'), A('Azul petróleo', '#2F5560'), A('Couro caramelo', '#8E5A33', { rugosidade: 0.5 })],
  laca: [A('Branco', '#F4F2EE'), A('Off-white', '#EDE8DE'), A('Fendi', '#CDBFAE'), A('Cinza', '#9B9893'), A('Grafite', '#3E3E3C'), A('Verde sálvia', '#9BA592'), A('Azul', '#4F6A80'), A('Preto', '#1E1E1E')],
  metal: [A('Inox', '#C8CACC', { metalico: 0.85, rugosidade: 0.35 }), A('Cromado', '#E3E5E8', { metalico: 0.95, rugosidade: 0.12 }), A('Preto fosco', '#2A2A2A', { metalico: 0.4, rugosidade: 0.7 }),
    A('Dourado', '#C9A24E', { metalico: 0.9, rugosidade: 0.25 }), A('Cobre', '#B87352', { metalico: 0.9, rugosidade: 0.3 }), A('Bronze', '#8C6A45', { metalico: 0.85, rugosidade: 0.4 })],
  pedra: [A('Mármore Carrara', '#E9E7E2', { rugosidade: 0.25 }), A('Travertino', '#D8C8AA', { rugosidade: 0.6 }), A('Granito preto', '#2F2F31', { rugosidade: 0.3 }), A('Quartzo branco', '#F1F0EC', { rugosidade: 0.3 })],
  vidro: [A('Transparente', '#E8F1F2', { transmissao: 0.95, rugosidade: 0.02 }), A('Fumê', '#6E7275', { transmissao: 0.75, rugosidade: 0.03 }), A('Bronze', '#9C7E5E', { transmissao: 0.75, rugosidade: 0.03 }),
    A('Leitoso', '#F2F2F0', { transmissao: 0.35, rugosidade: 0.4 }), A('Jateado', '#E6EAEA', { transmissao: 0.6, rugosidade: 0.55 }), A('Canelado', '#DDE6E6', { transmissao: 0.7, rugosidade: 0.3 }), A('Refletivo', '#9DA6AA', { transmissao: 0.4, rugosidade: 0.02, metalico: 0.6 })],
  ceramica: [A('Branco', '#F2F0EB', { rugosidade: 0.35 }), A('Terracota', '#B3653F'), A('Preto', '#232323', { rugosidade: 0.5 }), A('Verde', '#5F7A5B'), A('Cinza', '#8F8C87')],
  piso: [A('Carvalho', '#C9A97F'), A('Porcelanato claro', '#DCD7CF', { rugosidade: 0.35 }), A('Porcelanato cinza', '#A7A49E', { rugosidade: 0.35 }), A('Cimento queimado', '#8F8D88'), A('Mármore', '#E7E3DC', { rugosidade: 0.2 })],
  paredes: [A('Branco neve', '#F6F4EF'), A('Off-white', '#EEE9E0'), A('Areia', '#E3D7C3'), A('Cinza claro', '#C9C6C0'), A('Verde sálvia', '#B8C0AE'), A('Terracota', '#C99A7E'), A('Azul acinzentado', '#A9B4BC')],
}
const GRUPO_SLOT: Record<string, string> = {
  madeira: 'madeira', tecido: 'tecido', pessoa: 'tecido', laca: 'laca', folha: 'laca', batente: 'laca', principal: 'laca', plastico: 'laca', embalagem: 'laca',
  metal: 'metal', inox: 'metal', aluminio: 'metal', trilho: 'metal', pedra: 'pedra', vidro: 'vidro', garrafa: 'vidro', ceramica: 'ceramica',
  'corpo-banheira': 'ceramica', piso: 'piso', paredes: 'paredes', rotulo: 'laca', tampa: 'laca', cobertura: 'madeira', tronco: 'madeira', folhagem: 'tecido',
}
export const acabamentosDoSlot = (slot: string) => ACABAMENTOS[GRUPO_SLOT[slot] ?? 'laca'] ?? ACABAMENTOS.laca

export const PADRAO: Record<string, string> = {
  principal: '#B9A68C', tecido: '#CFC4B2', madeira: '#8B6A4A', metal: '#C8CACC', vidro: '#E8F1F2', pedra: '#E9E7E2',
  inox: '#C8CACC', plastico: '#EDEDED', borracha: '#3A3A3A', laca: '#F1EEE8', luz: '#FFF3D6',
  batente: '#E6E0D4', folha: '#F4F1EA', aluminio: '#B9BCBE', pessoa: '#A59C8E', garrafa: '#3E6B4A', rotulo: '#E8DCC2',
  tampa: '#B23A2E', embalagem: '#F3F1EC', ceramica: '#F2F0EB', cobertura: '#5A4632', tronco: '#6B5A3C', folhagem: '#2F5D34',
  'corpo-banheira': '#F7F7F5', agua: '#9FC6D6', trilho: '#B9BCBE',
}
export const ROTULO_SLOT: Record<string, string> = {
  principal: 'Principal', tecido: 'Tecido', madeira: 'Madeira', metal: 'Metal', vidro: 'Vidro', pedra: 'Pedra', inox: 'Inox',
  plastico: 'Plástico', borracha: 'Borracha', laca: 'Laca', luz: 'Luz', piso: 'Piso', paredes: 'Paredes',
  batente: 'Batente', folha: 'Folha', aluminio: 'Alumínio', pessoa: 'Pessoa', garrafa: 'Garrafa', rotulo: 'Rótulo', tampa: 'Tampa',
  embalagem: 'Embalagem', ceramica: 'Cerâmica', cobertura: 'Cobertura', tronco: 'Tronco', folhagem: 'Folhagem',
  'corpo-banheira': 'Corpo da banheira', agua: 'Água', trilho: 'Trilho',
}
const METALICOS = new Set(['metal', 'inox', 'aluminio', 'trilho'])

// geometria e material compartilhados entre instâncias (aditivo §7.5): uma caixa de 18 × 550 × 2100 é criada uma vez
// só e reaproveitada; quem precisa de cor própria clona o material (pintar). O que é compartilhado nunca é liberado.
const GEOS = new Map<string, any>(), MATS = new Map<string, any>()
function geo(chave: string, criar: () => any) {
  let g = GEOS.get(chave)
  if (!g) { g = criar(); g.userData.cache = true; GEOS.set(chave, g) }
  return g
}
function mat(slot: string) {
  let m = MATS.get(slot)
  if (!m) { m = novoMat(slot); m.userData.cache = true; MATS.set(slot, m) }
  return m
}
function novoMat(slot: string) {
  if (slot === 'vidro' || slot === 'garrafa' || slot === 'agua') {
    return new THREE.MeshPhysicalMaterial({ color: PADRAO[slot], roughness: 0.04, metalness: 0, transmission: slot === 'garrafa' ? 0.6 : 0.92,
      thickness: 0.006, ior: slot === 'agua' ? 1.33 : 1.5, transparent: true, opacity: 1 })
  }
  const m = new THREE.MeshStandardMaterial({ color: PADRAO[slot] ?? '#B0A898', roughness: METALICOS.has(slot) ? 0.35 : 0.8, metalness: METALICOS.has(slot) ? 0.85 : 0 })
  if (slot === 'luz') { m.emissive = new THREE.Color('#FFE8B8'); m.emissiveIntensity = 0 }
  return m
}
/** caixa em mm (largura x, profundidade y, altura z), apoiada no z0, centrada em (cx, cy) no sistema do projeto */
function caixa(slot: string, lx: number, ly: number, lz: number, cx = 0, cy = 0, z0 = 0) {
  const k = `b${lx.toFixed(1)}|${ly.toFixed(1)}|${lz.toFixed(1)}`
  const m = new THREE.Mesh(geo(k, () => new THREE.BoxGeometry(Math.max(lx, 0.5) / 1000, Math.max(lz, 0.5) / 1000, Math.max(ly, 0.5) / 1000)), mat(slot))
  m.position.copy(paraCena([cx, cy, z0 + lz / 2])); m.castShadow = true; m.receiveShadow = true
  m.userData.slot = slot
  return m
}
function cilindro(slot: string, r: number, h: number, cx = 0, cy = 0, z0 = 0, rTopo?: number, seg = 28) {
  const m = new THREE.Mesh(geo(`c${r.toFixed(1)}|${(rTopo ?? r).toFixed(1)}|${h.toFixed(1)}|${seg}`, () => new THREE.CylinderGeometry((rTopo ?? r) / 1000, r / 1000, h / 1000, seg)), mat(slot))
  m.position.copy(paraCena([cx, cy, z0 + h / 2])); m.castShadow = true; m.receiveShadow = true; m.userData.slot = slot
  return m
}
function elipsoide(slot: string, rx: number, ry: number, rz: number, cx: number, cy: number, cz: number) {
  const m = new THREE.Mesh(geo('esfera', () => new THREE.SphereGeometry(1, 18, 12)), mat(slot))
  m.scale.set(rx / 1000, rz / 1000, ry / 1000); m.position.copy(paraCena([cx, cy, cz])); m.castShadow = true; m.userData.slot = slot
  return m
}
/** caixa aberta em cima (gaveta, bandeja): fundo de espessura t e quatro paredes; fundo por cima em z0 + t */
function bandeja(slot: string, W: number, D: number, H: number, cx: number, cy: number, z0: number, t = 8) {
  const g = new THREE.Group()
  g.add(caixa(slot, W, D, t, cx, cy, z0), caixa(slot, t, D, H, cx - W / 2 + t / 2, cy, z0), caixa(slot, t, D, H, cx + W / 2 - t / 2, cy, z0),
    caixa(slot, W - 2 * t, t, H, cx, cy - D / 2 + t / 2, z0), caixa(slot, W - 2 * t, t, H, cx, cy + D / 2 - t / 2, z0))
  return g
}
type DefJunta = { eixo: 'x' | 'y' | 'z'; sentido: number; recolhe?: boolean; ocultoEmZero?: boolean }
/** componente: grupo com chave e rótulo; `pivo` (mm, no sistema do objeto) vira a origem — é em torno dele que gira */
function comp(chave: string, nome: string, pivo: number[] = [0, 0, 0], junta?: DefJunta) {
  const g = new THREE.Group(); g.name = chave
  g.userData.componente = chave; g.userData.rotulo = nome
  if (junta) g.userData.junta = junta
  g.position.copy(paraCena(pivo))
  return g
}
const em = (g: any, ...filhos: any[]) => { filhos.forEach(f => g.add(f)); return g }
/** posiciona uma peça (ou grupo) relativa ao pivô do componente */
const rel = (m: any, pivo: number[]) => { m.position.sub(paraCena(pivo)); return m }
function aleatorio(semente: number) {  // mulberry32: mesma semente, mesma planta
  let a = semente >>> 0
  return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
}

type Construtor = (w: number, d: number, h: number, v: Record<string, any>, p: any) => any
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
  POLTRONA: ['Poltrona', (w, d, h, v, p) => MODELOS.SOFA[1](Math.max(w, 700), d, h, v, p)],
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
    for (let i = 1; i <= 3; i++) {
      g.add(em(comp(`prateleira-${i}`, `Prateleira ${i}`, [0, 0, 0], i === 2 ? { eixo: 'z', sentido: 1 } : undefined),
        caixa('laca', w - 2 * t, d - 30, t, 0, 15, 80 + i * (h - 80) / 4)))
    }
    for (let i = 0; i < n; i++) {
      const esq = i === 0, xh = -w / 2 + 2 + (esq ? 0 : pw * 2), sinal = esq ? 1 : -1
      const pivo = [xh, frente - 10, 80], chave = n === 1 ? 'porta' : esq ? 'porta-esquerda' : 'porta-direita'
      const porta = comp(chave, n === 1 ? 'Porta' : esq ? 'Porta esquerda' : 'Porta direita', pivo, { eixo: 'z', sentido: -sinal })
      porta.add(rel(caixa('laca', pw - 3, t, h - 84, xh + sinal * (pw - 3) / 2, frente - 10, 80), pivo))
      porta.add(em(comp(`${chave}/puxador`, 'Puxador'), rel(caixa('metal', 16, 30, 180, xh + sinal * (pw - 50), frente - 30, 80 + (h - 84) / 2 - 90), pivo)))
      g.add(porta)
    }
    return g
  }],
  APARADOR: ['Aparador', (w, d, h, v, p) => MODELOS.ARMARIO[1](w, d, h, v, p)],
  BALCAO: ['Balcão de cozinha com gavetas', (w, d, h) => {
    const g = new THREE.Group(), t = 18, rodape = 100, hc = h - 30, W = w - 2 * t - 26, D = d - 80
    const zf1 = hc - 180, zf2 = zf1 - 280 - 3
    g.add(em(comp('lateral-esquerda', 'Lateral esquerda'), caixa('laca', t, d, hc, -w / 2 + t / 2, 0, 0)))
    g.add(em(comp('lateral-direita', 'Lateral direita'), caixa('laca', t, d, hc, w / 2 - t / 2, 0, 0)))
    g.add(em(comp('base', 'Base'), caixa('laca', w - 2 * t, d, t, 0, 0, rodape - t)))
    g.add(em(comp('fundo', 'Fundo'), caixa('laca', w - 2 * t, 6, hc - rodape, 0, d / 2 - 3, rodape)))
    g.add(em(comp('rodape', 'Rodapé'), caixa('laca', w - 2 * t, t, rodape - t, 0, -d / 2 + 40, 0)))
    g.add(em(comp('prateleira', 'Prateleira interna'), caixa('laca', w - 2 * t, d - 30, t, 0, 15, rodape + (zf2 - 3 - rodape) / 2)))
    g.add(em(comp('tampo', 'Tampo'), caixa('pedra', w + 20, d + 30, 30, 0, -15, hc)))
    const corredicas = comp('corredicas', 'Corrediças')
    for (const [i, zf, hg] of [[1, zf1, 180], [2, zf2, 280]]) {
      const pivo = [0, -d / 2, zf]
      const gav = comp(`gaveta-${i}`, `Gaveta ${i}`, pivo, { eixo: 'y', sentido: -1 })
      gav.add(rel(caixa('laca', w - 4, 18, hg - 4, 0, -d / 2 - 9, zf + 2), pivo))
      gav.add(rel(bandeja('madeira', W, D, hg - 50, 0, -d / 2 + 5 + D / 2, zf + 20, 12), pivo))
      gav.add(em(comp(`gaveta-${i}/puxador`, 'Puxador'), rel(caixa('metal', Math.min(400, w * 0.5), 25, 20, 0, -d / 2 - 30, zf + hg / 2 - 10), pivo)))
      g.add(gav)
      for (const s of [-1, 1]) corredicas.add(caixa('metal', 10, D, 35, s * (W / 2 + 6), -d / 2 + 5 + D / 2, zf + 40))
    }
    g.add(corredicas)
    const pivoP = [-w / 2 + 2, -d / 2, rodape]
    const porta = comp('porta', 'Porta', pivoP, { eixo: 'z', sentido: -1 })
    porta.add(rel(caixa('laca', w - 4, 18, zf2 - 3 - rodape - 2, -w / 2 + 2 + (w - 4) / 2, -d / 2 - 9, rodape), pivoP))
    porta.add(em(comp('porta/puxador', 'Puxador'), rel(caixa('metal', 16, 25, 160, w / 2 - 60, -d / 2 - 30, zf2 - 200), pivoP)))
    g.add(porta)
    return g
  }],
  DIVISOR_TALHERES: ['Divisor de talheres', (w, d, h) => {
    const g = new THREE.Group(), c = comp('corpo', 'Corpo')
    c.add(bandeja('plastico', w, d, h, 0, 0, 0, 4))
    for (const s of [-1, 1]) c.add(caixa('plastico', 4, d - 8, h - 4, s * w / 6, 0, 4))
    return em(g, c)
  }],
  TALHER: ['Talher', (w, d, h, v) => {
    const g = new THREE.Group(), c = comp('corpo', 'Talher'), tipo = v.tipo ?? 'garfo'
    c.add(caixa('metal', w * 0.45, d * 0.55, h * 0.35, 0, d * 0.22, 0))
    if (tipo === 'faca') c.add(caixa('metal', w * 0.75, d * 0.45, h * 0.2, 0, -d * 0.27, 0))
    else if (tipo === 'colher') c.add(elipsoide('metal', w / 2, d * 0.18, h * 0.3, 0, -d * 0.3, h * 0.3))
    else { c.add(caixa('metal', w, d * 0.18, h * 0.25, 0, -d * 0.1, 0)); for (let i = 0; i < 4; i++) c.add(caixa('metal', w * 0.12, d * 0.24, h * 0.2, -w * 0.42 + i * w * 0.28, -d * 0.31, 0)) }
    return em(g, c)
  }],
  GARRAFA: ['Garrafa', (w, _d, h) => {
    const g = new THREE.Group(), r = w / 2
    g.add(em(comp('corpo', 'Corpo'), cilindro('garrafa', r, h * 0.62), cilindro('garrafa', r * 0.4, h * 0.3, 0, 0, h * 0.62, r * 0.32)))
    g.add(em(comp('rotulo', 'Rótulo'), cilindro('rotulo', r + 1, h * 0.25, 0, 0, h * 0.2)))
    g.add(em(comp('tampa', 'Tampa'), cilindro('tampa', r * 0.36, h * 0.08, 0, 0, h * 0.92)))
    return g
  }],
  CAIXA_LEITE: ['Caixa de leite', (w, d, h) => {
    const g = new THREE.Group()
    g.add(em(comp('corpo', 'Embalagem'), caixa('embalagem', w, d, h * 0.86), caixa('embalagem', w, d * 0.5, h * 0.12, 0, 0, h * 0.86)))
    g.add(em(comp('tampa', 'Tampa'), cilindro('tampa', 12, 14, w * 0.2, -d * 0.1, h * 0.86)))
    return g
  }],
  VASO: ['Vaso', (w, d, h, v) => {
    const g = new THREE.Group(), r = Math.min(w, d) / 2, f = v.formato ?? 'cilindrico'
    const corpo = comp('corpo', 'Vaso')
    if (f === 'conico') corpo.add(cilindro('ceramica', r * 0.68, h, 0, 0, 0, r))
    else if (f === 'bojudo') corpo.add(elipsoide('ceramica', r, r, h * 0.5, 0, 0, h * 0.48), cilindro('ceramica', r * 0.85, h * 0.12, 0, 0, h * 0.86))
    else corpo.add(cilindro('ceramica', r, h))
    g.add(corpo)
    const cor = { terra: '#5A4632', pedriscos: '#BDB6AA', musgo: '#5E7A3A' }[v.cobertura as string] ?? '#5A4632'
    const cob = cilindro('cobertura', r * 0.86, 8, 0, 0, h - 48); cob.material = cob.material.clone(); cob.material.userData = {}; cob.material.color = new THREE.Color(cor)
    g.add(em(comp('cobertura', 'Cobertura'), cob))
    return g
  }],
  PLANTA: ['Planta', (w, d, h, v, p) => {
    const g = new THREE.Group(), rnd = aleatorio(Number(p?.semente ?? 7)), esp = v.especie ?? 'costela-de-adao', R = Math.min(w, d) / 2
    const tronco = comp('tronco', 'Tronco e caules'), folhas = comp('folhagem', 'Folhagem')
    const haste = (x0: number, y0: number, x1: number, y1: number, z1: number, r = 8) => {
      const a = new THREE.Vector3(x0 / 1000, 0, -y0 / 1000), b = new THREE.Vector3(x1 / 1000, z1 / 1000, -y1 / 1000)
      const m = new THREE.Mesh(new THREE.CylinderGeometry(r / 1000, r / 1000, a.distanceTo(b), 8), mat('tronco'))
      m.position.copy(a.clone().add(b).multiplyScalar(0.5)); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize())
      m.castShadow = true; m.userData.slot = 'tronco'; tronco.add(m)
    }
    if (esp === 'espada-de-sao-jorge') {
      for (let i = 0; i < 12; i++) {
        const a = rnd() * Math.PI * 2, rr = rnd() * R * 0.35, alt = h * (0.55 + rnd() * 0.45)
        const f = caixa('folhagem', 40 + rnd() * 30, 6, alt, Math.cos(a) * rr, Math.sin(a) * rr, 0)
        f.rotation.y = rnd() * Math.PI; f.rotation.z = (rnd() - 0.5) * 0.25; folhas.add(f)
      }
    } else if (esp === 'palmeira-areca') {
      for (let i = 0; i < 6; i++) {
        const a = rnd() * Math.PI * 2, x = Math.cos(a) * R * 0.5, y = Math.sin(a) * R * 0.5, alt = h * (0.6 + rnd() * 0.3)
        haste(Math.cos(a) * 30, Math.sin(a) * 30, x * 0.6, y * 0.6, alt, 10)
        for (let k = 0; k < 14; k++) {
          const t = k / 14, f = caixa('folhagem', 30, R * 0.55, 4, x * (0.6 + t * 0.8), y * (0.6 + t * 0.8), alt - t * t * h * 0.25)
          f.rotation.y = -a + Math.PI / 2; f.rotation.x = 0.3; folhas.add(f)
        }
      }
    } else {
      const n = esp === 'ficus-lira' ? 28 : esp === 'zamioculca' ? 30 : 9
      if (esp === 'ficus-lira') haste(0, 0, 0, 0, h * 0.55, 18)
      for (let i = 0; i < n; i++) {
        const a = rnd() * Math.PI * 2, rr = R * (0.25 + rnd() * 0.65)
        const z = esp === 'ficus-lira' ? h * (0.45 + rnd() * 0.55) : h * (0.35 + rnd() * 0.65)
        const x = Math.cos(a) * rr, y = Math.sin(a) * rr
        if (esp !== 'ficus-lira') haste(Math.cos(a) * 20, Math.sin(a) * 20, x, y, z - 30, esp === 'zamioculca' ? 6 : 9)
        const tam = esp === 'costela-de-adao' ? R * 0.42 : esp === 'zamioculca' ? 45 : R * 0.18
        const f = elipsoide('folhagem', tam, tam * 0.75, 4, x, y, z)
        f.rotation.y = -a; f.rotation.x = (rnd() - 0.5) * 0.9; folhas.add(f)
      }
    }
    return em(g, tronco, folhas)
  }],
  BANHEIRA: ['Banheira', (w, d, h, v) => {
    const g = new THREE.Group(), e = 60, estilo = v.estilo ?? 'minimalista'
    const corpo = comp('corpo', 'Corpo')
    const z0 = estilo === 'classica' ? 120 : 0, H = h - z0
    corpo.add(caixa('corpo-banheira', w, d, e, 0, 0, z0), caixa('corpo-banheira', e, d, H, -w / 2 + e / 2, 0, z0), caixa('corpo-banheira', e, d, H, w / 2 - e / 2, 0, z0),
      caixa('corpo-banheira', w - 2 * e, e, H, 0, -d / 2 + e / 2, z0), caixa('corpo-banheira', w - 2 * e, e, H, 0, d / 2 - e / 2, z0))
    if (estilo === 'classica') for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) corpo.add(cilindro('metal', 35, z0, sx * (w / 2 - 120), sy * (d / 2 - 100), 0, 25))
    if (estilo === 'luxo' || estilo === 'classica') corpo.add(caixa('corpo-banheira', w + 30, d + 30, 30, 0, 0, h - 30))
    if (estilo === 'basica') corpo.add(caixa('corpo-banheira', w, 20, h, 0, -d / 2 - 10, 0))
    g.add(corpo)
    const agua = comp('agua', 'Água', [0, 0, z0 + e], { eixo: 'z', sentido: 1, ocultoEmZero: true })
    agua.add(rel(caixa('agua', w - 2 * e - 4, d - 2 * e - 4, 4, 0, 0, z0 + e - 4), [0, 0, z0 + e]))
    g.add(agua)
    return g
  }],
  TORNEIRA: ['Torneira', (w, d, h, v) => {
    const g = new THREE.Group(), m = v.montagem ?? 'PISO', c = comp('corpo', 'Torneira')
    if (m === 'PAREDE') { c.add(cilindro('metal', w / 2, 40, 0, d / 2 - 20, h / 2 - 20), caixa('metal', 30, d, 30, 0, 0, h / 2)) }
    else {
      c.add(cilindro('metal', w / 2, h - 40))
      c.add(caixa('metal', 28, d, 28, 0, -d / 2 + w / 4, h - 40), caixa('metal', 28, 28, 80, 0, -d + w / 2 + 14, h - 110))
      c.add(caixa('metal', 70, 14, 20, 0, w / 2 + 10, h * 0.55))
    }
    return em(g, c)
  }],
  CORTINA: ['Cortina', (w, d, h) => {
    const g = new THREE.Group()
    g.add(em(comp('trilho', 'Trilho'), caixa('trilho', w, 30, 30, 0, 0, h - 30)))
    for (const [lado, s] of [['esquerdo', -1], ['direito', 1]] as const) {
      const pivo = [s * w / 2, 0, 0], p = comp(`painel-${lado}`, `Painel ${lado}`, pivo, { eixo: 'x', sentido: 1, recolhe: true })
      const largura = w / 2, pregas = 8
      for (let i = 0; i < pregas; i++) {
        const x = s * w / 2 - s * (largura / pregas) * (i + 0.5)
        p.add(rel(caixa('tecido', largura / pregas + 2, 18, h - 60, x, (i % 2 ? 1 : -1) * Math.max(10, d / 4 - 10), 20), pivo))
      }
      g.add(p)
    }
    return g
  }],
  LUMINARIA: ['Luminária de piso', (w, _d, h) => {
    const g = new THREE.Group()
    g.add(em(comp('base', 'Base'), caixa('metal', w * 0.8, w * 0.8, 30)))
    g.add(em(comp('haste', 'Haste'), caixa('metal', 25, 25, h - 300, 0, 0, 30)))
    const cupula = em(comp('cupula', 'Cúpula'), caixa('tecido', w, w, 300, 0, 0, h - 300), caixa('luz', w * 0.3, w * 0.3, 40, 0, 0, h - 180))
    const luz = new THREE.PointLight('#FFE2B0', 1, 0, 2); luz.position.copy(paraCena([0, 0, h - 160])); luz.userData.luz = 'lampada'; cupula.add(luz)
    return em(g, cupula)
  }],
  PENDENTE: ['Pendente', (w, _d, h) => {
    const g = new THREE.Group()
    g.add(em(comp('cabo', 'Cabo'), cilindro('metal', 3, h - 220, 0, 0, 220)))
    const cup = em(comp('cupula', 'Cúpula'), cilindro('metal', w / 2, 220, 0, 0, 0, w * 0.12), cilindro('luz', w * 0.16, 30, 0, 0, 10))
    const luz = new THREE.PointLight('#FFE2B0', 1, 0, 2); luz.position.copy(paraCena([0, 0, 0])); luz.userData.luz = 'lampada'; cup.add(luz)
    return em(g, cup)
  }],
  SPOT: ['Spot de embutir', (w, _d, h) => {
    const g = new THREE.Group(), c = em(comp('corpo', 'Spot'), cilindro('metal', w / 2, h), cilindro('luz', w * 0.32, 6, 0, 0, -2))
    const luz = new THREE.SpotLight('#FFE2B0', 1, 0, THREE.MathUtils.degToRad(18), 0.4, 2)
    luz.position.copy(paraCena([0, 0, 0])); luz.target.position.copy(paraCena([0, 0, -1000])); luz.userData.luz = 'lampada'
    c.add(luz, luz.target)
    return em(g, c)
  }],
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
  GELADEIRA: ['Geladeira', (w, d, h) => {
    const g = new THREE.Group(), frente = -d / 2, hf = h * 0.3, p = 40, sec = (h - hf - p) / 4
    // carcaça oca (dá para ver dentro com a porta aberta)
    g.add(em(comp('corpo', 'Corpo'), caixa('inox', p, d - 40, h, -w / 2 + p / 2, 20, 0), caixa('inox', p, d - 40, h, w / 2 - p / 2, 20, 0),
      caixa('inox', w - 2 * p, d - 40, p, 0, 20, h - p), caixa('inox', w - 2 * p, d - 40, p, 0, 20, 0),
      caixa('inox', w - 2 * p, p, h - 2 * p, 0, d / 2 - p / 2, p), caixa('inox', w - 2 * p, d - 40, 30, 0, 20, h - hf - 15)))
    g.add(em(comp('interior', 'Interior'), caixa('plastico', w - 2 * p, 4, h - hf - p - 15, 0, d / 2 - p - 2, p)))
    for (let i = 1; i <= 3; i++) {
      g.add(em(comp(`prateleira-${i}`, `Prateleira ${i}`, [0, 0, 0], i === 2 ? { eixo: 'z', sentido: 1 } : undefined),
        caixa('vidro', w - 2 * p - 10, d - 200, 6, 0, 30, p + i * sec)))
    }
    const pg = [0, frente + 30, p]
    g.add(em(comp('gaveta-legumes', 'Gaveta de legumes', pg, { eixo: 'y', sentido: -1 }), rel(bandeja('plastico', w - 2 * p - 20, d - 160, 220, 0, 25, p + 10, 8), pg)))
    const luzInt = em(comp('luz-interna', 'Luz interna'), caixa('luz', 120, 40, 20, 0, d / 2 - 120, h - hf - p - 50))
    const pl = new THREE.PointLight('#FFFFFF', 0, 0, 2); pl.position.copy(paraCena([0, 0, h - hf - p - 80])); pl.userData.luz = 'luz-interna'; luzInt.add(pl)
    g.add(luzInt)
    const porta = (chave: string, nome: string, z0: number, alt: number) => {
      const pivo = [w / 2, frente, z0]
      const c = comp(chave, nome, pivo, { eixo: 'z', sentido: 1 })
      c.add(rel(caixa('inox', w, 50, alt - 6, 0, frente - 25, z0), pivo))
      c.add(em(comp(`${chave}/puxador`, 'Puxador'), rel(caixa('metal', 25, 40, Math.min(400, alt * 0.6), -w / 2 + 60, frente - 70, z0 + alt * 0.2), pivo)))
      c.add(em(comp(`${chave}/suporte-garrafas`, 'Suporte de garrafas'), rel(bandeja('plastico', w - 120, 90, 80, 0, frente + 60, z0 + 120, 6), pivo)))
      return c
    }
    g.add(porta('porta-geladeira', 'Porta da geladeira', 0, h - hf))
    g.add(porta('porta-freezer', 'Porta do freezer', h - hf, hf))
    return g
  }],
  PESSOA: ['Pessoa (escala)', (w, _d, h) => {
    const g = new THREE.Group(), k = h / 1750, ombro = Math.max(w, 300) * 0.44
    for (const [lado, x] of [['esquerda', -1], ['direita', 1]] as const) {
      const quadril = [x * 95 * k, 0, 900 * k]
      g.add(em(comp(`perna-${lado}`, `Perna ${lado}`, quadril), rel(caixa('pessoa', 130 * k, 150 * k, 880 * k, x * 95 * k, 0, 20 * k), quadril)))
      const ombroP = [x * (ombro / 2 + 45 * k), 0, 1430 * k]
      g.add(em(comp(`braco-${lado === 'esquerda' ? 'esquerdo' : 'direito'}`, `Braço ${lado === 'esquerda' ? 'esquerdo' : 'direito'}`, ombroP, { eixo: 'x', sentido: 1 }),
        rel(caixa('pessoa', 90 * k, 100 * k, 640 * k, ombroP[0], 0, 790 * k), ombroP)))
    }
    g.add(em(comp('tronco', 'Tronco'), caixa('pessoa', ombro, 230 * k, 560 * k, 0, 0, 900 * k)))
    g.add(em(comp('cabeca', 'Cabeça'), elipsoide('pessoa', 110 * k, 110 * k, 110 * k, 0, 0, 1610 * k)))
    return g
  }],
}
export const NOMES_MODELOS = Object.fromEntries(Object.entries(MODELOS).map(([k, [n]]) => [k, n]))

// ---- porta, janela e passagem --------------------------------------------------------------------------------------
// O grupo da abertura vive no sistema da parede (metros do three.js): x ao longo da parede (0 = canto esquerdo do
// vão), y para cima (0 = peitoril), z perpendicular; a parede ocupa z de 0 a s·E (s = +1 se o lado de fora for +z).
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
  const grupoComp = (chave: string, nome: string, x = 0, z = 0, junta?: DefJunta) => {
    const c = new THREE.Group(); c.name = chave; c.userData.componente = chave; c.userData.rotulo = nome; c.position.set(x / 1000, 0, z / 1000)
    if (junta) c.userData.junta = junta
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
      const f = grupoComp(chave, nome, x, -s * 25, { eixo: 'z', sentido: (larg > 0 ? 1 : -1) * s })  // abre para dentro
      const a = larg > 0 ? 4 : larg + 4, b = larg > 0 ? larg - 4 : -4
      f.add(bx('folha', a, b, 6, H - 4, -20, 20))
      const mac = grupoComp(`${chave}/macaneta`, 'Maçaneta')
      const xm = larg > 0 ? larg - 70 : larg + 70
      mac.add(bx('metal', xm - 60, xm + 60, 1000, 1025, -55, -20), bx('metal', xm - 60, xm + 60, 1000, 1025, 20, 55))
      f.add(mac)
      g.add(f)
    }
  } else if (tipo === 'JANELA') {
    const zc = s * E / 2
    const painel = (chave: string, nome: string, x0: number, x1: number, dz: number, junta?: DefJunta) => {
      const f = grupoComp(chave, nome, 0, 0, junta), z = zc + dz
      f.add(bx('vidro', x0 + 40, x1 - 40, 40, H - 40, z - 3, z + 3))
      f.add(bx('aluminio', x0, x1, 0, 40, z - 15, z + 15), bx('aluminio', x0, x1, H - 40, H, z - 15, z + 15),
        bx('aluminio', x0, x0 + 40, 40, H - 40, z - 15, z + 15), bx('aluminio', x1 - 40, x1, 40, H - 40, z - 15, z + 15))
      return f
    }
    g.add(painel('folha-fixa', 'Folha fixa', L / 2 - 30, L, 16 * s))
    g.add(painel('folha-movel', 'Folha de correr', 0, L / 2 + 30, -16 * s, { eixo: 'x', sentido: 1 }))
  }
  return g
}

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

/** reflexos suaves de um ambiente claro (metal, vidro e água deixam de ficar pretos) */
function reflexos(renderer: any) {
  const pm = new THREE.PMREMGenerator(renderer), sc = new THREE.Scene()
  sc.add(new THREE.Mesh(new THREE.BoxGeometry(12, 6, 12), new THREE.MeshBasicMaterial({ color: '#BDB6AA', side: THREE.BackSide })))
  const painel = (x: number, y: number, z: number, w: number, h: number, rx: number, ry: number) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: '#FFFFFF', side: THREE.DoubleSide }))
    m.position.set(x, y, z); m.rotation.set(rx, ry, 0); sc.add(m)
  }
  painel(0, 2.9, 0, 7, 4, Math.PI / 2, 0); painel(-5.9, 1.6, 0, 5, 2.4, 0, Math.PI / 2); painel(0, 1.6, -5.9, 4, 2.4, 0, 0)
  const tex = pm.fromScene(sc, 0.04).texture
  pm.dispose()
  return tex
}

// OBB a partir da caixa local de uma malha (para colisão das articulações na tela)
type Caixa = { c: any; e: any[]; h: number[]; nome: string }
function obbDe(m: any, folga = 0.002): Caixa | null {
  if (!m.geometry) return null
  if (!m.geometry.boundingBox) m.geometry.computeBoundingBox()
  const bb = m.geometry.boundingBox, c = bb.getCenter(new THREE.Vector3()), t = bb.getSize(new THREE.Vector3())
  const pos = new THREE.Vector3(), q = new THREE.Quaternion(), esc = new THREE.Vector3()
  m.matrixWorld.decompose(pos, q, esc)
  return {
    c: c.applyMatrix4(m.matrixWorld), e: [new THREE.Vector3(1, 0, 0).applyQuaternion(q), new THREE.Vector3(0, 1, 0).applyQuaternion(q), new THREE.Vector3(0, 0, 1).applyQuaternion(q)],
    h: [Math.max(0, t.x * Math.abs(esc.x) / 2 - folga), Math.max(0, t.y * Math.abs(esc.y) / 2 - folga), Math.max(0, t.z * Math.abs(esc.z) / 2 - folga)], nome: '',
  }
}
function sat(a: Caixa, b: Caixa) {
  const t = b.c.clone().sub(a.c), eixos = [...a.e, ...b.e]
  for (const u of a.e) for (const v of b.e) eixos.push(u.clone().cross(v))
  for (const L of eixos) {
    if (L.lengthSq() < 1e-10) continue
    const ra = a.h[0] * Math.abs(a.e[0].dot(L)) + a.h[1] * Math.abs(a.e[1].dot(L)) + a.h[2] * Math.abs(a.e[2].dot(L))
    const rb = b.h[0] * Math.abs(b.e[0].dot(L)) + b.h[1] * Math.abs(b.e[1].dot(L)) + b.h[2] * Math.abs(b.e[2].dot(L))
    if (Math.abs(t.dot(L)) > ra + rb) return false
  }
  return true
}

// ---- visualizador ----------------------------------------------------------------------------------------------------

type Arraste = { tipo: 'mover' | 'girar' | 'parede' | 'altura' | 'abertura' | 'junta'; alvo: any; plano: any; p0: any; base: any; extra?: any; ativo: boolean; x0: number; y0: number }

export class EditorCena {
  renderer: any; cena: any; camera: any; orbita: any; raiz: any
  objetos = new Map<string, any>()      // chave do nó → Object3D
  nos = new Map<string, No>()
  selecao: Selecao = null
  dentroDe: string | null = null        // objeto "aberto" para mexer nas peças
  editavel = true
  somenteNavegar = false                // tela cheia de apresentação: só câmera
  passoMm = 10
  planta = false
  cortar = true
  aoSelecionar?: (s: Selecao) => void
  aoSoltar?: (s: Selecao, posicao_mm: number[], rotacao_q: number[]) => void
  aoSoltarParede?: (s: Selecao, d: { deslocamento_mm: number; altura_mm: number }) => void
  aoSoltarAbertura?: (s: Selecao, d: { distancia_mm: number; peitoril_mm: number }) => void
  aoSoltarJunta?: (chave: string, junta: string, valor: number) => void
  aoQuadro?: () => void
  aoCarregarModelo?: () => void
  obterModelo?: (produtoId: number) => Promise<ArrayBuffer>
  obterArquivoCatalogo?: (versaoId: number) => Promise<ArrayBuffer>
  private realce: any = null; private quadro = 0; private parar = false
  private glbs = new Map<string, Promise<any>>()
  private paredesDe = new Map<string, any[]>()
  private paredes: any[] = []
  private cotas: any[] = []
  private perspectiva: any
  private sol: any; private ceu: any
  private alcas: any                     // anel de giro e bolinha de altura (fora da árvore)
  private anel: any; private botaoGiro: any; private botaoAltura: any
  private arraste: Arraste | null = null
  private ray = new THREE.Raycaster()

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFShadowMap
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    host.appendChild(this.renderer.domElement)
    this.cena = new THREE.Scene(); this.cena.background = new THREE.Color('#ECE9E2')
    this.cena.environment = reflexos(this.renderer); this.cena.environmentIntensity = 0.55
    this.ceu = new THREE.HemisphereLight('#FFFFFF', '#B5AA98', 0.95); this.cena.add(this.ceu)
    const sol = new THREE.DirectionalLight('#FFF6E8', 1.5); sol.position.set(8, 12, 6); sol.castShadow = true; this.sol = sol
    sol.shadow.mapSize.set(2048, 2048); Object.assign(sol.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15 })
    this.cena.add(sol)
    const grade = new THREE.GridHelper(40, 40, '#C9C2B4', '#DDD7CC'); grade.userData.fixo = true; this.cena.add(grade)
    this.raiz = new THREE.Group(); this.cena.add(this.raiz)
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.02, 400)
    this.camera.position.set(6, 7, 9)
    this.perspectiva = this.camera
    this.orbita = new OrbitControls(this.camera, this.renderer.domElement); this.orbita.enableDamping = true
    // alças discretas em IJP Olive
    this.alcas = new THREE.Group(); this.cena.add(this.alcas)
    const oliva = new THREE.MeshBasicMaterial({ color: '#7C7562', transparent: true, opacity: 0.55, depthTest: false, side: THREE.DoubleSide })
    this.anel = new THREE.Mesh(new THREE.RingGeometry(0.985, 1, 96), oliva); this.anel.rotation.x = -Math.PI / 2; this.anel.renderOrder = 20
    this.botaoGiro = new THREE.Mesh(new THREE.CircleGeometry(1, 32), new THREE.MeshBasicMaterial({ color: '#7C7562', depthTest: false }))
    this.botaoGiro.rotation.x = -Math.PI / 2; this.botaoGiro.renderOrder = 21; this.botaoGiro.userData.alca = 'girar'
    this.botaoAltura = new THREE.Mesh(new THREE.SphereGeometry(0.06, 20, 14), new THREE.MeshBasicMaterial({ color: '#7C7562', depthTest: false }))
    this.botaoAltura.renderOrder = 21; this.botaoAltura.userData.alca = 'altura'
    this.alcas.add(this.anel, this.botaoGiro, this.botaoAltura); this.alcas.visible = false
    const el = this.renderer.domElement
    el.addEventListener('pointerdown', this.aoApertar, { capture: true })
    el.addEventListener('pointermove', this.aoMover)
    el.addEventListener('pointerup', this.aoSoltarPonteiro)
    el.addEventListener('dblclick', this.aoDuploClique)
    el.style.touchAction = 'none'
    this.ajustar()
    const laco = () => {
      if (this.parar) return
      this.quadro = requestAnimationFrame(laco)
      this.orbita.update(); this.cortarParedes(); this.realce?.update?.(); this.posicionarAlcas()
      this.renderer.render(this.cena, this.camera)
      this.aoQuadro?.()
    }
    laco()
  }

  /** "maquete": esconde as paredes entre a câmera e o ambiente, para ver e mexer no que está dentro */
  private cortarParedes() {
    const n = new THREE.Vector3(), p = new THREE.Vector3(), q = new THREE.Quaternion()
    const s = this.selecao, tipoSel = s ? this.nos.get(s.chave)?.tipo : null
    const sel = s?.parede != null ? this.paredesDe.get(s.chave)?.[s.parede] : tipoSel === 'ABERTURA' ? this.objetos.get(s!.chave)?.parent?.parent : null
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

  // ---- montagem -----------------------------------------------------------------------------------------------------
  /** monta (ou remonta) a cena inteira a partir dos nós; a seleção é preservada; a memória de vídeo antiga é liberada */
  montar(nos: No[]) {
    this.raiz.traverse((o: any) => {
      if (o.userData.compartilhado) return
      if (!o.geometry?.userData?.cache) o.geometry?.dispose?.()
      const ms = Array.isArray(o.material) ? o.material : o.material ? [o.material] : []
      ms.forEach((m: any) => { if (m.userData?.cache) return; m.map?.dispose?.(); m.dispose?.() })
    })
    while (this.raiz.children.length) this.raiz.remove(this.raiz.children[0])
    this.objetos.clear(); this.nos.clear(); this.paredes = []; this.paredesDe.clear(); this.cotas = []
    nos.forEach(n => this.nos.set(n.chave, n))
    const filhos = new Map<string | null, No[]>()
    nos.forEach(n => { const l = filhos.get(n.pai) ?? []; l.push(n); filhos.set(n.pai, l) })
    const criar = (n: No, pai: any) => {
      let o: any
      if (n.tipo === 'ABERTURA') {  // vive no grupo da sua parede (anda com ela)
        const wg = this.paredesDe.get(n.pai ?? '')?.[n.propriedades?.parede]
        if (!wg) return
        o = this.abertura(n, wg); wg.userData.corpo.add(o)
      } else {
        o = this.objeto(n)
        let destino = n.tipo === 'OBJETO' && pai.userData?.corpo ? pai.userData.corpo : pai
        const enc = n.propriedades?.encaixe
        if (enc?.componente && pai.userData?.corpo) destino = this.componenteObj(pai.userData.corpo, enc.componente) ?? destino
        destino.add(o)
      }
      this.objetos.set(n.chave, o)
      ;(filhos.get(n.chave) ?? []).forEach(f => criar(f, o))
    }
    ;(filhos.get(null) ?? []).forEach(n => criar(n, this.raiz))
    this.aplicarIluminacao()
    nos.forEach(n => { const o = this.objetos.get(n.chave); if (o?.userData.corpo) this.aplicarLuzes(n, o.userData.corpo) })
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
    const piso = new THREE.Mesh(new THREE.ShapeGeometry(forma), new THREE.MeshStandardMaterial({ color: n.materiais.piso?.cor ?? '#C9A97F', roughness: n.materiais.piso?.rugosidade ?? 0.85 }))
    piso.rotation.x = -Math.PI / 2; piso.receiveShadow = true; piso.userData.slot = 'piso'; piso.userData.piso = true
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
      wg.userData = { no: n.chave, parede: i, s, comprimento: L, altura: H, espessura: E, corpo, malha,
        normal: new THREE.Vector3(s * (b[1] - a[1]) / L, 0, s * (b[0] - a[0]) / L) }
      g.add(wg); grupos.push(wg); this.paredes.push(wg)
      const cota = rotulo(`${Math.round(L).toLocaleString('pt-BR')} mm`)
      cota.position.copy(paraCena([(a[0] + b[0]) / 2 + wg.userData.normal.x * (E + 350), (a[1] + b[1]) / 2 - wg.userData.normal.z * (E + 350), H + 50]))
      cota.visible = this.planta; g.add(cota); this.cotas.push(cota)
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

  private modelo(n: No) {
    const [w, d, h] = n.dimensoes_mm ?? [500, 500, 500]
    let tipo = (n.modelo ?? '').split(':')
    const v = { ...(n.definicao?.variantes_atuais ?? {}), ...(n.propriedades?.variantes ?? {}) }
    const base = (n.definicao as any)?.modelo_base as string | undefined, versaoId = (n.definicao as any)?.versao_id as number | undefined
    if (tipo[0] === 'catalogo' && base?.startsWith('generico:')) tipo = base.split(':')  // catálogo com genérico de base
    let g: any
    if (tipo[0] === 'produto' && this.obterModelo) {
      g = MODELOS.CAIXA[1](w, d, h, v, n.propriedades)
      this.vestirGlb(n, g, `p${tipo[1]}`, () => this.obterModelo!(+tipo[1]), w, d, h)
    } else if (tipo[0] === 'catalogo' && base === 'arquivo' && versaoId && this.obterArquivoCatalogo) {
      g = MODELOS.CAIXA[1](w, d, h, v, n.propriedades)
      this.vestirGlb(n, g, `c${versaoId}`, () => this.obterArquivoCatalogo!(versaoId), w, d, h)
    } else {
      const chave = (tipo[1] ?? 'CAIXA').toUpperCase()
      g = (MODELOS[chave] ?? MODELOS.CAIXA)[1](w, d, h, v, n.propriedades)
    }
    // acabamento escolhido por variante (banheira, torneira) antes das cores da instância
    const fin: Record<string, Acabamento> = {
      'branco-brilhante': A('', '#F7F7F5', { rugosidade: 0.12 }), 'branco-fosco': A('', '#F2F1EE', { rugosidade: 0.6 }), pedra: A('', '#CFC8BC', { rugosidade: 0.7 }),
      cobre: A('', '#B87352', { metalico: 0.85, rugosidade: 0.3 }), acrilico: A('', '#FAFAF8', { rugosidade: 0.25 }), 'solid-surface': A('', '#EDEBE6', { rugosidade: 0.45 }),
      cromado: A('', '#E3E5E8', { metalico: 0.95, rugosidade: 0.12 }), 'inox-escovado': A('', '#C8CACC', { metalico: 0.85, rugosidade: 0.4 }), 'preto-fosco': A('', '#2A2A2A', { metalico: 0.4, rugosidade: 0.7 }),
      dourado: A('', '#C9A24E', { metalico: 0.9, rugosidade: 0.25 }), bronze: A('', '#8C6A45', { metalico: 0.85, rugosidade: 0.4 }),
    }
    if (v.acabamento && fin[v.acabamento]) this.pintar(g, { [tipo[1]?.toUpperCase() === 'BANHEIRA' ? 'corpo-banheira' : 'metal']: fin[v.acabamento] })
    this.pintar(g, n.materiais)
    return g
  }

  private vestirGlb(n: No, g: any, k: string, carregar: () => Promise<ArrayBuffer>, w: number, d: number, h: number) {
    let p = this.glbs.get(k)
    if (!p) { p = carregar().then(b => new Promise((ok, falha) => new GLTFLoader().parse(b, '', (x: any) => ok(x.scene), falha))); this.glbs.set(k, p) }
    p.then((cena: any) => {
      const modelo = cena.clone(true), caixa = new THREE.Box3().setFromObject(modelo), tam = new THREE.Vector3(), centro = new THREE.Vector3()
      caixa.getSize(tam); caixa.getCenter(centro)
      const enc = new THREE.Group()
      modelo.position.set(-centro.x, -caixa.min.y, -centro.z)
      enc.add(modelo); enc.scale.set(w / 1000 / (tam.x || 1), h / 1000 / (tam.y || 1), d / 1000 / (tam.z || 1))
      modelo.traverse((o: any) => {
        if (o !== modelo && o.name && o.children.some((c: any) => c.isMesh) || (o.isMesh && o.parent === modelo)) {
          o.userData.componente = (o.name || `parte-${o.id}`).toLowerCase().replace(/[^a-z0-9_-]+/g, '-').slice(0, 60)
          o.userData.rotulo = o.name || 'Parte'
        }
        if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.userData.slot = o.userData.slot ?? 'principal'; o.userData.compartilhado = true }
      })
      while (g.children.length) g.remove(g.children[0])
      g.add(enc)
      this.aplicarComponentes(n, g)
      if (this.selecao?.chave === n.chave) this.selecionar(this.selecao, false)
      this.aoCarregarModelo?.()
    }).catch(() => undefined)
  }

  private pintar(g: any, materiais: Record<string, any>) {
    g.traverse((m: any) => {
      if (!m.isMesh) return
      const def = materiais[m.userData.slot]
      if (!def) return
      m.material = m.material.clone(); m.material.userData = {}; m.userData.compartilhado = false
      if (def.cor) m.material.color = new THREE.Color(def.cor)
      if (def.rugosidade != null) m.material.roughness = def.rugosidade
      if (def.metalico != null) m.material.metalness = def.metalico
      if (def.transmissao != null && 'transmission' in m.material) m.material.transmission = def.transmissao
    })
  }

  /** pose das peças: repouso → ajuste manual da instância → articulação (valor da junta, recalculado do repouso) */
  private aplicarComponentes(n: No, corpo: any) {
    const juntas = n.definicao?.juntas ?? {}
    corpo.traverse((c: any) => {
      const chave = c.userData.componente
      if (!chave) return
      if (!c.userData.repouso) c.userData.repouso = { p: c.position.clone(), q: c.quaternion.clone(), s: c.scale.clone() }
      const alt = n.componentes?.[chave] ?? {}
      c.position.copy(alt.posicao_mm ? paraCena(alt.posicao_mm) : c.userData.repouso.p)
      c.quaternion.copy(alt.rotacao_q ? qParaCena(alt.rotacao_q) : c.userData.repouso.q)
      c.scale.copy(c.userData.repouso.s)
      if (c.userData.junta) this.poseJunta(c, Number(alt.junta ?? juntas[chave]?.padrao ?? 0), juntas[chave]?.unidade)
      c.visible = alt.visivel !== false && !(c.userData.junta?.ocultoEmZero && !Number(alt.junta ?? 0))
      if (alt.materiais) this.pintar(c, alt.materiais)
    })
  }

  private poseJunta(c: any, valor: number, unidade?: string) {
    const j: DefJunta = c.userData.junta
    if (!j) return
    const base = c.userData.repouso
    if (unidade === 'graus') {
      c.quaternion.copy(base.q).multiply(new THREE.Quaternion().setFromAxisAngle(EIXO[j.eixo], THREE.MathUtils.degToRad(valor * j.sentido)))
    } else if (j.recolhe) {
      c.scale.x = base.s.x * (1 - 0.8 * Math.min(100, Math.max(0, valor)) / 100)
    } else {
      c.position.copy(base.p).add(EIXO[j.eixo].clone().multiplyScalar(j.sentido * valor / 1000))
    }
    c.visible = !(j.ocultoEmZero && !valor)
  }

  /** luzes: estado da instância (ligada, K, lm, dimmer), circuito (interruptor) e regras (luz interna com a porta) */
  aplicarLuzes(n: No, corpo: any) {
    const defs = n.definicao?.luzes ?? {}
    if (!Object.keys(defs).length) return
    const im = [...this.nos.values()].find(x => x.tipo === 'IMOVEL'), circ = im?.propriedades?.circuitos ?? {}
    for (const [chave, def] of Object.entries<any>(defs)) {
      const st = { ligada: true, dimmer: 100, ...def, ...(n.propriedades?.luz ?? {}) }
      let on = st.ligada !== false && (!st.circuito || circ[st.circuito] !== false)
      if (def.regra === 'PORTAS') {
        const modo = st.modo ?? 'PORTAS'
        on = modo === 'LIGADA' || (modo === 'PORTAS' && (def.portas ?? []).some((p: string) => Number(n.componentes?.[p]?.junta ?? 0) > 0))
      }
      const cd = candela(st.fluxo_lm ?? 800, def.tipo, st.angulo_feixe) * (st.dimmer ?? 100) / 100
      corpo.traverse((o: any) => {
        if (o.isLight && o.userData.luz === chave) {
          o.color = corKelvin(st.temperatura_k ?? 2700); o.intensity = on ? cd * ESCALA_LUZ : 0
          if (o.isSpotLight && st.angulo_feixe) o.angle = THREE.MathUtils.degToRad(st.angulo_feixe / 2)
          o.castShadow = !!st.sombra && on
        }
      })
      const dono = chave === 'lampada' ? corpo : this.componenteObj(corpo, chave)
      dono?.traverse((m: any) => {
        if (m.isMesh && m.userData.slot === 'luz') { if (m.material.userData?.cache) { m.material = m.material.clone(); m.material.userData = {} } m.material.emissive = corKelvin(st.temperatura_k ?? 2700); m.material.emissiveIntensity = on ? 1.2 * (st.dimmer ?? 100) / 100 : 0 }
      })
    }
  }

  /** cena de luz: Dia, Noite, Aconchego ou personalizada; norte gira o sol */
  private aplicarIluminacao() {
    const im = [...this.nos.values()].find(x => x.tipo === 'IMOVEL'), il = { sol: 1.5, ceu: 0.95, exposicao: 1, norte_graus: 0, ...(im?.propriedades?.iluminacao ?? {}) }
    this.sol.intensity = il.sol; this.ceu.intensity = il.ceu; this.renderer.toneMappingExposure = il.exposicao
    const a = THREE.MathUtils.degToRad(il.norte_graus ?? 0)
    this.sol.position.set(8 * Math.cos(a) - 6 * Math.sin(a), 12, 8 * Math.sin(a) + 6 * Math.cos(a))
    this.cena.background = new THREE.Color(il.preset === 'NOITE' ? '#1C1F24' : il.preset === 'ACONCHEGO' ? '#2A241E' : '#ECE9E2')
    this.cena.environmentIntensity = il.preset === 'NOITE' ? 0.05 : il.preset === 'ACONCHEGO' ? 0.12 : 0.55
  }

  private componenteObj(corpo: any, chave: string) {
    let achado: any = null
    corpo?.traverse((o: any) => { if (!achado && o.userData.componente === chave) achado = o })
    return achado
  }
  componentes(chave: string): Componente[] {
    const o = this.objetos.get(chave)
    return o?.userData.corpo ? componentesDe(o.userData.corpo) : []
  }
  poseComponente(chave: string, comp: string) {
    const c = this.componenteObj(this.objetos.get(chave)?.userData.corpo, comp)
    return c ? { posicao_mm: deCena(c.position), rotacao_q: qDeCena(c.quaternion) } : null
  }

  // ---- seleção e alças ----------------------------------------------------------------------------------------------
  private alvo(s: Selecao) {
    if (!s) return null
    if (s.parede != null) return this.paredesDe.get(s.chave)?.[s.parede]?.userData.malha ?? null
    const o = this.objetos.get(s.chave)
    return s.componente ? this.componenteObj(o?.userData.corpo, s.componente) : o
  }

  selecionar(s: Selecao, avisar = true) {
    if (this.somenteNavegar) s = null
    this.selecao = s
    if (this.realce) { this.cena.remove(this.realce); this.realce.geometry?.dispose?.(); this.realce = null }
    const alvo = this.alvo(s), no = s ? this.nos.get(s.chave) : null
    if (alvo && no && no.tipo !== 'IMOVEL' && no.tipo !== 'PAVIMENTO' && !(no.tipo === 'AMBIENTE' && s?.parede == null)) {
      this.realce = new THREE.BoxHelper(alvo, s?.componente ? '#B9A67A' : '#7C7562'); this.realce.renderOrder = 19
      this.realce.material.depthTest = false; this.realce.material.transparent = true; this.realce.material.opacity = 0.9
      this.cena.add(this.realce)
    }
    if (avisar) this.aoSelecionar?.(s)
  }

  /** anel de giro em volta do objeto selecionado (no chão) e bolinha de altura no topo da parede selecionada */
  private posicionarAlcas() {
    const s = this.selecao, no = s ? this.nos.get(s.chave) : null
    this.anel.visible = this.botaoGiro.visible = this.botaoAltura.visible = false
    this.alcas.visible = !!s && this.editavel && !this.somenteNavegar && !no?.bloqueado
    if (!this.alcas.visible || !no) return
    if (s?.parede != null) {
      const wg = this.paredesDe.get(s.chave)?.[s.parede]
      if (!wg || this.planta) return
      const p = new THREE.Vector3(0, wg.userData.altura / 1000 * wg.userData.malha.scale.y, wg.userData.corpo.position.z)
      wg.localToWorld(p); this.botaoAltura.position.copy(p); this.botaoAltura.visible = true
      const d = this.camera.position.distanceTo(p); this.botaoAltura.scale.setScalar(this.planta ? 1 : Math.max(0.6, d / 8))
      return
    }
    if (no.tipo !== 'OBJETO' || s?.componente) return
    const o = this.objetos.get(no.chave)
    if (!o) return
    const [w, d] = no.dimensoes_mm ?? [500, 500]
    const centro = new THREE.Vector3(); o.getWorldPosition(centro)
    const r = Math.hypot(w, d) / 2000 + 0.18
    this.anel.position.set(centro.x, centro.y + 0.004, centro.z); this.anel.scale.setScalar(r); this.anel.visible = true
    const q = new THREE.Quaternion(); o.getWorldQuaternion(q)
    const frente = new THREE.Vector3(0, 0, 1).applyQuaternion(q); frente.y = 0; frente.normalize()  // "frente" (−Y do projeto) do objeto
    this.botaoGiro.position.set(centro.x + frente.x * r, centro.y + 0.005, centro.z + frente.z * r)
    const dist = this.camera.position.distanceTo(this.botaoGiro.position)
    this.botaoGiro.scale.setScalar(this.planta ? Math.max(0.06, r * 0.08) : Math.max(0.05, dist * 0.012)); this.botaoGiro.visible = true
  }

  /** posição na tela (px, relativa ao palco) do topo da seleção, para a barrinha de ações */
  telaDe(s: Selecao = this.selecao): { x: number; y: number } | null {
    const alvo = this.alvo(s)
    if (!alvo) return null
    const caixa = new THREE.Box3().setFromObject(alvo)
    if (caixa.isEmpty()) return null
    const p = new THREE.Vector3((caixa.min.x + caixa.max.x) / 2, caixa.max.y, (caixa.min.z + caixa.max.z) / 2).project(this.camera)
    if (p.z > 1) return null
    return { x: (p.x + 1) / 2 * this.host.clientWidth, y: (1 - p.y) / 2 * this.host.clientHeight }
  }

  // ---- ponteiro: clique seleciona; arrastar mexe; nada de alças coloridas -------------------------------------------
  private ponto(e: PointerEvent | MouseEvent) {
    const r = this.renderer.domElement.getBoundingClientRect()
    return new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1)
  }
  private escolher(e: PointerEvent | MouseEvent) {
    this.ray.setFromCamera(this.ponto(e), this.camera)
    const visivel = (o: any) => { for (; o; o = o.parent) if (!o.visible) return false; return true }
    return this.ray.intersectObjects(this.raiz.children, true).find((h: any) => visivel(h.object) && !h.object.userData.cota && !h.object.isLight)
  }
  private noPlano(e: PointerEvent | MouseEvent, plano: any) {
    this.ray.setFromCamera(this.ponto(e), this.camera)
    return this.ray.ray.intersectPlane(plano, new THREE.Vector3())
  }
  private selecaoDe(o: any): Selecao {
    while (o && !o.userData.no) o = o.parent
    if (!o) return null
    return o.userData.parede != null ? { chave: o.userData.no, parede: o.userData.parede } : { chave: o.userData.no }
  }
  private noDe(o: any): string | null { while (o && !o.userData.no) o = o.parent; return o?.userData.no ?? null }
  private compDe(o: any, chaveNo: string): string | null {
    let c: string | null = null
    while (o && o.userData.no !== chaveNo) { if (!c && o.userData.componente) c = o.userData.componente; o = o.parent }
    return c
  }
  private juntaDe(o: any, chaveNo: string): any {  // a peça articulada mais próxima (porta, gaveta, prateleira) dentro do objeto
    while (o && o.userData.no !== chaveNo) { if (o.userData.junta) return o; o = o.parent }
    return null
  }
  private planoHorizontal(y: number) { return new THREE.Plane(new THREE.Vector3(0, 1, 0), -y) }

  private aoApertar = (e: PointerEvent) => {
    this.toque = [e.clientX, e.clientY]
    if (e.button !== 0) return
    this.arraste = null
    if (this.somenteNavegar || !this.editavel) return
    // alças primeiro (anel de giro, bolinha de altura)
    this.ray.setFromCamera(this.ponto(e), this.camera)
    const alca = this.alcas.visible ? this.ray.intersectObjects([this.botaoGiro, this.botaoAltura, this.anel], false).find((h: any) => h.object.visible) : null
    const s = this.selecao
    if (alca && s) {
      if (alca.object === this.botaoAltura && s.parede != null) {
        const wg = this.paredesDe.get(s.chave)![s.parede]
        const n = new THREE.Vector3().subVectors(this.camera.position, alca.point); n.y = 0; n.normalize()
        const plano = new THREE.Plane().setFromNormalAndCoplanarPoint(n, alca.point)
        this.iniciar(e, { tipo: 'altura', alvo: wg, plano, p0: alca.point.clone(), base: wg.userData.altura, ativo: true, x0: e.clientX, y0: e.clientY })
        return
      }
      const o = this.objetos.get(s.chave)
      if (o) {
        const c = new THREE.Vector3(); o.getWorldPosition(c)
        const plano = this.planoHorizontal(c.y)
        const p0 = this.noPlano(e, plano)
        if (p0) { this.iniciar(e, { tipo: 'girar', alvo: o, plano, p0, base: o.quaternion.clone(), extra: { c }, ativo: true, x0: e.clientX, y0: e.clientY }); return }
      }
    }
    const hit = this.escolher(e)
    if (!hit) return
    const alvoSel = this.selecaoDe(hit.object)
    const no = alvoSel ? this.nos.get(alvoSel.chave) : null
    if (!no || no.bloqueado) return
    // dentro do objeto: arrastar uma peça articulada mexe a articulação
    if (this.dentroDe && this.noDe(hit.object) === this.dentroDe) {
      const c = this.juntaDe(hit.object, this.dentroDe), j = c ? this.nos.get(this.dentroDe)?.definicao?.juntas?.[c.userData.componente] : null
      if (c && j) {
        const pivo = new THREE.Vector3(); c.getWorldPosition(pivo)
        const eixoMundo = EIXO[c.userData.junta.eixo].clone().transformDirection(c.parent.matrixWorld)
        let plano: any
        if (j.unidade === 'graus') plano = new THREE.Plane().setFromNormalAndCoplanarPoint(eixoMundo, hit.point)
        else { const n = new THREE.Vector3().subVectors(this.camera.position, hit.point); n.sub(eixoMundo.clone().multiplyScalar(n.dot(eixoMundo))).normalize(); plano = new THREE.Plane().setFromNormalAndCoplanarPoint(n, hit.point) }
        const atual = Number(this.nos.get(this.dentroDe)?.componentes?.[c.userData.componente]?.junta ?? 0)
        this.iniciar(e, { tipo: 'junta', alvo: c, plano, p0: hit.point.clone(), base: atual, extra: { pivo, eixoMundo, j, chave: this.dentroDe }, ativo: false, x0: e.clientX, y0: e.clientY })
        return
      }
    }
    if (alvoSel?.parede != null) {
      const wg = this.paredesDe.get(alvoSel.chave)![alvoSel.parede]
      const plano = this.planoHorizontal(hit.point.y)
      this.iniciar(e, { tipo: 'parede', alvo: wg, plano, p0: hit.point.clone(), base: 0, extra: { sel: alvoSel }, ativo: false, x0: e.clientX, y0: e.clientY })
      return
    }
    if (no.tipo === 'ABERTURA') {
      const o = this.objetos.get(no.chave)
      this.iniciar(e, { tipo: 'abertura', alvo: o, plano: this.planoHorizontal(hit.point.y), p0: hit.point.clone(), base: o.position.x, extra: { sel: alvoSel }, ativo: false, x0: e.clientX, y0: e.clientY })
      return
    }
    if (no.tipo === 'OBJETO') {
      const o = this.objetos.get(no.chave), w0 = new THREE.Vector3(); o.getWorldPosition(w0)
      const plano = this.planoHorizontal(w0.y)
      const p0 = this.noPlano(e, plano)
      if (p0) this.iniciar(e, { tipo: 'mover', alvo: o, plano, p0, base: w0, extra: { sel: alvoSel, local0: o.position.clone() }, ativo: false, x0: e.clientX, y0: e.clientY })
    }
  }

  private iniciar(e: PointerEvent, a: Arraste) {
    this.arraste = a
    this.orbita.enabled = false
    this.renderer.domElement.setPointerCapture?.(e.pointerId)
  }

  private aoMover = (e: PointerEvent) => {
    const a = this.arraste
    if (!a) return
    if (!a.ativo) {
      if (Math.hypot(e.clientX - a.x0, e.clientY - a.y0) < 5) return
      a.ativo = true
      if (a.extra?.sel && (this.selecao?.chave !== a.extra.sel.chave || this.selecao?.parede !== a.extra.sel.parede)) this.selecionar(a.extra.sel)
    }
    const p = this.noPlano(e, a.plano)
    if (!p) return
    const passo = (this.passoMm || 1) / 1000
    if (a.tipo === 'mover') {
      const nova = a.base.clone().add(p.sub(a.p0))
      const local = a.alvo.parent.worldToLocal(nova)
      const mm = deCena(local)
      mm[0] = Math.round(mm[0] / (passo * 1000)) * passo * 1000; mm[1] = Math.round(mm[1] / (passo * 1000)) * passo * 1000; mm[2] = deCena(a.extra.local0)[2]
      const encostado = this.encostar(a.alvo, mm)
      a.alvo.position.copy(paraCena(encostado ?? mm))
    } else if (a.tipo === 'girar') {
      const c = a.extra.c
      const ang = (v: any) => Math.atan2(-(v.z - c.z), v.x - c.x)
      let da = ang(p) - ang(a.p0)
      const passoG = e.shiftKey ? 1 : 15
      da = THREE.MathUtils.degToRad(Math.round(THREE.MathUtils.radToDeg(da) / passoG) * passoG)
      a.alvo.quaternion.copy(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), da).multiply(a.base))
      a.extra.graus = THREE.MathUtils.radToDeg(da)
    } else if (a.tipo === 'parede') {
      const wg = a.alvo, n = wg.userData.normal.clone().applyQuaternion(wg.parent.getWorldQuaternion(new THREE.Quaternion()))
      let d = p.clone().sub(a.p0).dot(n)
      d = Math.round(d / passo) * passo
      wg.userData.corpo.position.z = d * wg.userData.s
      a.extra.d = d
    } else if (a.tipo === 'altura') {
      const wg = a.alvo
      let h = a.base / 1000 + (p.y - a.p0.y)
      h = Math.max(0.1, Math.round(h / passo) * passo)
      wg.userData.malha.scale.y = h / (a.base / 1000)
      a.extra = { h }
    } else if (a.tipo === 'abertura') {
      const o = a.alvo, wg = o.parent.parent, eixo = new THREE.Vector3(1, 0, 0).transformDirection(wg.matrixWorld)
      let x = a.base + p.clone().sub(a.p0).dot(eixo)
      const no = this.nos.get(o.userData.no)!, L = wg.userData.comprimento / 1000, larg = (no.dimensoes_mm?.[0] ?? 800) / 1000
      x = -L / 2 + Math.round((x + L / 2) / passo) * passo
      o.position.x = Math.max(-L / 2, Math.min(L / 2 - larg, x))
    } else if (a.tipo === 'junta') {
      const { pivo, eixoMundo, j } = a.extra
      let valor: number
      if (j.unidade === 'graus') {
        const u = a.p0.clone().sub(pivo), v = p.clone().sub(pivo)
        const ang = Math.atan2(eixoMundo.dot(u.clone().cross(v)), u.dot(v))
        valor = a.base + THREE.MathUtils.radToDeg(ang) * a.alvo.userData.junta.sentido
      } else if (a.alvo.userData.junta.recolhe) {
        valor = a.base + p.clone().sub(a.p0).dot(eixoMundo) * 100 * a.alvo.userData.junta.sentido
      } else {
        valor = a.base + p.clone().sub(a.p0).dot(eixoMundo) * 1000 * a.alvo.userData.junta.sentido
      }
      const passoJ = j.passo ?? 1
      valor = Math.max(j.min, Math.min(j.max, Math.round(valor / passoJ) * passoJ))
      this.poseJunta(a.alvo, valor, j.unidade)
      a.extra.valor = valor
    }
  }

  private aoSoltarPonteiro = (e: PointerEvent) => {
    const a = this.arraste
    this.arraste = null
    this.orbita.enabled = true
    if (a?.ativo) {
      const s = this.selecao
      if (a.tipo === 'mover' || a.tipo === 'girar') { if (s) this.aoSoltar?.(s, deCena(a.alvo.position).map(v => Math.round(v * 10) / 10), qDeCena(a.alvo.quaternion)) }
      else if (a.tipo === 'parede' && s) this.aoSoltarParede?.(s, { deslocamento_mm: Math.round((a.extra.d ?? 0) * 10000) / 10, altura_mm: a.alvo.userData.altura })
      else if (a.tipo === 'altura' && s) this.aoSoltarParede?.(s, { deslocamento_mm: 0, altura_mm: Math.round((a.extra?.h ?? a.base / 1000) * 10000) / 10 })
      else if (a.tipo === 'abertura' && s) {
        const wg = a.alvo.parent.parent
        this.aoSoltarAbertura?.(s, { distancia_mm: Math.round((a.alvo.position.x * 1000 + wg.userData.comprimento / 2) * 10) / 10, peitoril_mm: Math.round(a.alvo.position.y * 10000) / 10 })
      } else if (a.tipo === 'junta' && a.extra.valor != null) this.aoSoltarJunta?.(a.extra.chave, a.alvo.userData.componente, a.extra.valor)
      return
    }
    if (a?.tipo === 'girar' || a?.tipo === 'altura') return
    // clique simples (sem arrastar a câmera): seleciona o que está visível
    if (e.button !== 0 || Math.hypot(e.clientX - this.toque[0], e.clientY - this.toque[1]) > 5) return
    this.clicar(e)
  }
  private toque = [0, 0]
  private clicar(e: PointerEvent) {
    if (this.somenteNavegar) return
    const hit = this.escolher(e)
    if (!hit) { this.dentroDe = null; this.selecionar(null); return }
    if (this.dentroDe) {
      const comp = this.compDe(hit.object, this.dentroDe)
      if (comp && this.noDe(hit.object) === this.dentroDe) { this.selecionar({ chave: this.dentroDe, componente: comp }); return }
      this.dentroDe = null
    }
    this.selecionar(this.selecaoDe(hit.object))
  }
  private aoDuploClique = (e: MouseEvent) => {
    if (this.somenteNavegar) return
    const hit = this.escolher(e), chave = hit ? this.noDe(hit.object) : null
    const no = chave ? this.nos.get(chave) : null
    if (!chave || !no || !['OBJETO', 'ABERTURA'].includes(no.tipo)) return
    // duplo clique numa peça articulada: abre/fecha; senão entra no objeto para escolher a peça
    const c = this.juntaDe(hit.object, chave), j = c ? no.definicao?.juntas?.[c.userData.componente] : null
    this.dentroDe = chave
    if (c && j && this.editavel && !no.bloqueado) {
      const atual = Number(no.componentes?.[c.userData.componente]?.junta ?? 0)
      const alvo = Math.abs(atual - j.min) < 1e-6 ? (j.max > 0 ? j.max : j.min) : j.min
      const valor = j.unidade === 'graus' && j.max > 90 ? (alvo === j.max ? 90 : alvo) : alvo
      this.selecionar({ chave, componente: c.userData.componente })
      this.aoSoltarJunta?.(chave, c.userData.componente, Math.max(j.min, Math.min(j.max, valor)))
      return
    }
    const comp = this.compDe(hit.object, chave)
    this.selecionar(comp ? { chave, componente: comp } : { chave })
  }
  subirNivel() {
    const s = this.selecao
    if (s?.componente) {
      const pai = s.componente.includes('/') ? s.componente.slice(0, s.componente.lastIndexOf('/')) : null
      this.selecionar(pai ? { chave: s.chave, componente: pai } : { chave: s.chave })
    } else if (s?.parede != null) this.selecionar({ chave: s.chave })
    else { this.dentroDe = null; this.selecionar(null) }
  }

  // ---- ajudas de posicionamento --------------------------------------------------------------------------------------
  /** encosta o objeto na parede mais próxima (até 150 mm) sem girar; devolve a posição em mm ou null */
  private encostar(o: any, mm: number[], raio = 150): number[] | null {
    const no = this.nos.get(o.userData.no), pai = this.nos.get(no?.pai ?? '')
    if (!no || !pai || pai.tipo !== 'AMBIENTE' || no.propriedades?.encaixe) return null
    const c: number[][] = pai.propriedades.contorno_mm ?? [], k = c.length
    if (k < 3) return null
    const [w, d] = no.dimensoes_mm ?? [500, 500], ang = THREE.MathUtils.degToRad(giroZ(qDeCena(o.quaternion)))
    const ux = [Math.cos(ang), Math.sin(ang)], uy = [-Math.sin(ang), Math.cos(ang)]
    const area = c.reduce((s, p, i) => s + p[0] * c[(i + 1) % k][1] - c[(i + 1) % k][0] * p[1], 0), s = area > 0 ? 1 : -1
    const out = [...mm]
    let n = 0
    for (let i = 0; i < k && n < 2; i++) {
      const a = c[i], b = c[(i + 1) % k], L = Math.hypot(b[0] - a[0], b[1] - a[1])
      const t = [(b[0] - a[0]) / L, (b[1] - a[1]) / L], nin = [-s * t[1], s * t[0]]  // normal para dentro
      const e = Math.abs(ux[0] * nin[0] + ux[1] * nin[1]) * w / 2 + Math.abs(uy[0] * nin[0] + uy[1] * nin[1]) * d / 2
      const rel = [out[0] - a[0], out[1] - a[1]], ao_longo = rel[0] * t[0] + rel[1] * t[1]
      if (ao_longo < -w / 2 || ao_longo > L + w / 2) continue
      const folga = rel[0] * nin[0] + rel[1] * nin[1] - e
      if (Math.abs(folga) <= raio) { out[0] -= folga * nin[0]; out[1] -= folga * nin[1]; n++ }
    }
    return n ? out.map(v => Math.round(v * 10) / 10) : null
  }

  /** "Encostar na parede": gira o objeto para ficar de costas para a parede mais próxima e encosta nela */
  encostarNaParede(chave: string): { posicao_mm: number[]; rotacao_q: number[] } | null {
    const o = this.objetos.get(chave), no = this.nos.get(chave), pai = this.nos.get(no?.pai ?? '')
    if (!o || !no || !pai || pai.tipo !== 'AMBIENTE') return null
    const c: number[][] = pai.propriedades.contorno_mm ?? [], k = c.length, p = no.posicao_mm
    const area = c.reduce((s, q, i) => s + q[0] * c[(i + 1) % k][1] - c[(i + 1) % k][0] * q[1], 0), s = area > 0 ? 1 : -1
    let melhor: { dist: number; nin: number[] } | null = null
    for (let i = 0; i < k; i++) {
      const a = c[i], b = c[(i + 1) % k], L = Math.hypot(b[0] - a[0], b[1] - a[1]), t = [(b[0] - a[0]) / L, (b[1] - a[1]) / L]
      const nin = [-s * t[1], s * t[0]], rel = [p[0] - a[0], p[1] - a[1]], ao = rel[0] * t[0] + rel[1] * t[1]
      if (ao < 0 || ao > L) continue
      const dist = rel[0] * nin[0] + rel[1] * nin[1]
      if (dist >= 0 && (!melhor || dist < melhor.dist)) melhor = { dist, nin }
    }
    if (!melhor) return null
    // costas (+Y local) para a parede: a frente (−Y local) aponta para dentro (nin)
    const ang = Math.atan2(-melhor.nin[0], melhor.nin[1]) + Math.PI
    const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), ang)
    const rot = [q.x, q.y, q.z, q.w]
    const tmp = o.quaternion.clone(); o.quaternion.copy(qParaCena(rot))
    const pos = this.encostar(o, p, 1e9) ?? p
    o.quaternion.copy(tmp)
    return { posicao_mm: pos, rotacao_q: rot.map(v => Math.round(v * 1e9) / 1e9) }
  }

  /** lugar no mundo do item (pai = ambiente/grupo mais próximo acima do dono), para soltar o conteúdo ao remover o dono */
  lugarSolto(chave: string): { pai: string; posicao_mm: number[]; rotacao_q: number[] } | null {
    const o = this.objetos.get(chave)
    let n = this.nos.get(chave), pai: No | undefined
    while (n && n.pai) { pai = this.nos.get(n.pai); if (pai && (pai.tipo === 'AMBIENTE' || pai.tipo === 'GRUPO')) break; n = pai }
    const po = pai ? this.objetos.get(pai.chave) : null
    if (!o || !pai || !po) return null
    o.updateWorldMatrix(true, false); po.updateWorldMatrix(true, false)
    const m = new THREE.Matrix4().copy(po.matrixWorld).invert().multiply(o.matrixWorld)
    const p = new THREE.Vector3(), q = new THREE.Quaternion(), e = new THREE.Vector3()
    m.decompose(p, q, e)
    return { pai: pai.chave, posicao_mm: deCena(p).map(v => Math.round(v * 10) / 10), rotacao_q: qDeCena(q) }
  }

  /**
   * Testa a articulação do valor atual até o alvo, em passos pequenos (volume varrido aproximado), contra as outras
   * peças e objetos (caixas orientadas). Devolve o último valor livre e com quem bateu.
   */
  testarJunta(chave: string, junta: string, alvo: number): { livre: boolean; ultimoLivre: number; com: string[] } {
    const no = this.nos.get(chave), o = this.objetos.get(chave), j = no?.definicao?.juntas?.[junta]
    const c = this.componenteObj(o?.userData.corpo, junta)
    if (!no || !o || !j || !c) return { livre: true, ultimoLivre: alvo, com: [] }
    const atual = Number(no.componentes?.[junta]?.junta ?? 0)
    const moveis = new Set<any>(); c.traverse((m: any) => { if (m.isMesh) moveis.add(m) })
    // obstáculos: malhas visíveis fora da peça (e fora da própria parede, no caso de porta/janela)
    const ignorar = new Set<any>(); if (no.tipo === 'ABERTURA') o.parent?.parent?.traverse((m: any) => ignorar.add(m))
    const nomeDe = (m: any) => { const k = this.noDe(m); const n = k ? this.nos.get(k) : null; const comp = k ? this.compDe(m, k) : null; return n ? (k === chave && comp ? `${n.nome} (${comp})` : n.nome) : 'parede' }
    const obst: any[] = []
    this.raiz.traverse((m: any) => {
      if (!m.isMesh || moveis.has(m) || ignorar.has(m) || m.userData.piso || m.userData.cota) return
      for (let x = m; x; x = x.parent) if (!x.visible) return
      // a própria carcaça encosta na peça fechada: mesmo objeto só conta se for outra peça articulada ou conteúdo
      if (this.noDe(m) === chave && !this.juntaDe(m, chave) && !(m.userData.slot === 'paredes')) return
      obst.push(m)
    })
    const passos = Math.max(2, Math.ceil(Math.abs(alvo - atual) / (j.unidade === 'graus' ? 5 : 20)))
    let ultimo = atual
    const com = new Set<string>()
    for (let i = 1; i <= passos; i++) {
      const v = atual + (alvo - atual) * i / passos
      this.poseJunta(c, v, j.unidade); o.updateMatrixWorld(true)
      const caixasM = [...moveis].map(m => obbDe(m)).filter(Boolean) as Caixa[]
      let bate = false
      for (const ob of obst) {
        const cb = obbDe(ob)
        if (cb && caixasM.some(cm => sat(cm, cb))) { bate = true; com.add(nomeDe(ob)) }
      }
      if (bate) break
      ultimo = v
    }
    this.poseJunta(c, atual, j.unidade); o.updateMatrixWorld(true)
    return { livre: com.size === 0, ultimoLivre: Math.round(ultimo * 10) / 10, com: [...com] }
  }

  // ---- vistas --------------------------------------------------------------------------------------------------------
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
    this.sol.castShadow = !planta
    this.cotas.forEach(x => { x.visible = planta })
    this.orbita.update()
  }

  enquadrar() {
    if (this.planta) { this.vista(true); return }
    const caixa = new THREE.Box3().setFromObject(this.raiz)
    if (caixa.isEmpty()) return
    const c = caixa.getCenter(new THREE.Vector3()), t = caixa.getSize(new THREE.Vector3()).length()
    this.camera.position.set(c.x + t * 0.6, c.y + t * 0.7, c.z + t * 0.8); this.orbita.target.copy(c); this.orbita.update()
  }

  imagem(largura?: number, altura?: number): string {
    if (largura && altura) {  // render em alta resolução (o palco volta ao tamanho depois)
      const w = this.host.clientWidth, h = this.host.clientHeight, pr = this.renderer.getPixelRatio()
      const alcas = this.alcas.visible, realce = this.realce?.visible
      this.alcas.visible = false; if (this.realce) this.realce.visible = false
      this.renderer.setPixelRatio(1); this.renderer.setSize(largura, altura, false)
      const cam = this.camera
      if (cam.isPerspectiveCamera) { cam.aspect = largura / altura; cam.updateProjectionMatrix() }
      this.renderer.render(this.cena, cam)
      const url = this.renderer.domElement.toDataURL('image/jpeg', 0.93)
      this.renderer.setPixelRatio(pr); this.renderer.setSize(w, h); this.ajustar()
      this.alcas.visible = alcas; if (this.realce) this.realce.visible = realce
      return url
    }
    this.renderer.render(this.cena, this.camera)
    return this.renderer.domElement.toDataURL('image/jpeg', 0.92)
  }

  /** câmera atual (para o render guardar exatamente o enquadramento) */
  camera_atual() {
    const p = this.camera.position, t = this.orbita.target
    return { posicao: [p.x, p.y, p.z], alvo: [t.x, t.y, t.z], planta: this.planta, fov: this.perspectiva.fov }
  }
  usarCamera(c: { posicao: number[]; alvo: number[]; planta?: boolean }) {
    if (c.planta) { this.vista(true); return }
    if (this.planta) this.vista(false)
    this.camera.position.set(c.posicao[0], c.posicao[1], c.posicao[2]); this.orbita.target.set(c.alvo[0], c.alvo[1], c.alvo[2]); this.orbita.update()
  }

  destruir() {
    this.parar = true; cancelAnimationFrame(this.quadro)
    const el = this.renderer.domElement
    el.removeEventListener('pointerdown', this.aoApertar, { capture: true } as any)
    el.removeEventListener('pointermove', this.aoMover)
    el.removeEventListener('pointerup', this.aoSoltarPonteiro)
    el.removeEventListener('dblclick', this.aoDuploClique)
    this.montar([])
    this.orbita.dispose(); this.renderer.dispose(); el.remove()
  }
}
