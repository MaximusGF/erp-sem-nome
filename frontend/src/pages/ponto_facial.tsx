// claude-2 — Ponto facial (piloto): cadastro do rosto no perfil e batida no tablet da empresa, pelo canal do relógio (REP).
// No aparelho, o MediaPipe (detector leve, ~5 ms por quadro) só GUIA a pessoa e fotografa na hora certa: de frente →
// vira para o lado sorteado → volta. O servidor decide tudo com OpenCV (YuNet + SFace + MiniFASNet).
import { Fragment, useCallback, useEffect, useRef, useState } from 'react'  // claude-2 — Fragment: lista da jornada
import { api, dataBR, getColigada, getFilial, getToken, hoje } from '../api'
import Modal from '../components/Modal'

const F = '/folha/ponto-facial'
const hora = (s?: string | null) => (s ? s.slice(11, 16) : '')
const RESULTADO: Record<string, [string, string]> = {
  APROVADA: ['Ponto registrado', 'APROVADO'], CADASTRADA: ['Rosto cadastrado', 'APROVADO'],
  ROSTO_DUPLICADO: ['Rosto já cadastrado para outra pessoa', 'CANCELADO'],
  ROSTO_DIFERENTE: ['Rosto não confere', 'CANCELADO'], SEM_PROVA_DE_VIDA: ['Sem prova de vida', 'CANCELADO'],
  CAPTURA_INCONSISTENTE: ['Rostos diferentes na captura', 'CANCELADO'], REPETIDA: ['Reenvio recusado', 'CANCELADO'],
  DESAFIO_INVALIDO: ['Desafio inválido', 'CANCELADO'], BLOQUEADA: ['Bloqueado', 'CANCELADO'],
  NAO_RECONHECIDO: ['Rosto não reconhecido', 'CANCELADO'], AMBIGUO: ['Rostos parecidos: repetir', 'CANCELADO'],
  JA_REGISTRADA: ['Já registrada', 'ABERTO'], SEM_VINCULO: ['Sem usuário vinculado', 'CANCELADO'],
  SEM_REGISTRO: ['Reconhecido, batida não registrada', 'CANCELADO'],  // claude-2 — sem relógio de ponto na filial
}
const Resultado = ({ r }: { r: string }) => {
  const [rotulo, cls] = RESULTADO[r] ?? [r, '']
  return <span className={`status ${cls}`}>{rotulo}</span>
}
const similaridade = (t: any) => (t.distancia == null ? '—'
  : `${t.distancia.toFixed(2).replace('.', ',')} (limite ${Number(t.limiar).toFixed(2).replace('.', ',')})`)

const INSTRUCAO: Record<string, string> = {
  FRENTE: 'Olhe para a câmera', ESQUERDA: 'Vire o rosto para a sua ESQUERDA ←',
  DIREITA: 'Vire o rosto para a sua DIREITA →', VOLTA: 'Volte de frente', ENVIANDO: 'Conferindo…',
}

type Resposta = { resultado: string; mensagem: string; distancia?: number; limiar?: number; ponto?: any; [k: string]: any }

// ---- app Android do tablet (Capacitor): a mesma tela, falando com o sistema web pelo endereço configurado --------------
const CHAVE_SERVIDOR = 'erp_tablet_servidor'
const SERVIDOR_PADRAO = 'https://erp-grupo-ijp.up.railway.app'
const noApp = () => !!(window as any).Capacitor?.isNativePlatform?.()
const lerServidor = () => { try { return localStorage.getItem(CHAVE_SERVIDOR) || '' } catch { return '' } }

/** Chamada do tablet da empresa: só o código do tablet (sem login de pessoa). No app, vai pela camada nativa (sem CORS). */
async function doTablet(codigo: string, caminho: string, corpo?: unknown, metodo?: 'GET' | 'POST') {
  const method = metodo ?? (corpo === undefined && caminho.endsWith('estado') ? 'GET' : 'POST')
  const headers: Record<string, string> = { ...(codigo ? { 'X-Totem-Token': codigo } : {}), ...(corpo !== undefined ? { 'Content-Type': 'application/json' } : {}) }
  const erro = (d: any, status: number) => Object.assign(new Error(typeof d?.detail === 'string' ? d.detail : 'Falha ao falar com o servidor'), { status })
  const http = (window as any).Capacitor?.Plugins?.CapacitorHttp
  if (noApp() && http) {
    const base = lerServidor().replace(/\/+$/, '')
    let r: any
    try {
      r = await http.request({ url: `${base}/api${F}${caminho}`, method, headers, data: corpo, connectTimeout: 15000, readTimeout: 30000 })
    } catch {
      throw Object.assign(new Error(`Sem conexão com o sistema (${base}). Confira o Wi-Fi do tablet e o endereço.`), { status: 0 })
    }
    let dados = r.data ?? {}
    if (typeof dados === 'string') { try { dados = JSON.parse(dados) } catch { dados = {} } }
    if (r.status >= 400) throw erro(dados, r.status)
    return dados
  }
  const res = await fetch(`/api${F}${caminho}`, { method, headers, body: corpo !== undefined ? JSON.stringify(corpo) : undefined })
  const dados = await res.json().catch(() => ({}))
  if (!res.ok) throw erro(dados, res.status)
  return dados
}

// ---- câmera compartilhada: no tablet fica aberta entre uma batida e outra (a próxima pessoa não espera abrir) ------------
let camera: MediaStream | null = null
let abrindo: Promise<MediaStream> | null = null
let emUso = 0
function abrirCamera(): Promise<MediaStream> {
  emUso++
  if (camera && camera.getVideoTracks().some(t => t.readyState === 'live')) return Promise.resolve(camera)
  if (!abrindo) {
    abrindo = navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } }, audio: false })
      .then(s => { camera = s; return s }).finally(() => { abrindo = null })
  }
  return abrindo
}
function soltarCamera(manter: boolean) {
  emUso = Math.max(0, emUso - 1)
  if (manter) return
  setTimeout(() => { if (emUso === 0 && camera) { camera.getTracks().forEach(t => t.stop()); camera = null } }, 400)
}

// ---- MediaPipe: detector de rosto no aparelho (carregado uma vez; no tablet, já na tela inicial) ----------------------
const MP = '/ponto-facial/mediapipe'
let detector: Promise<any> | null = null
export function carregarDetector(): Promise<any> {
  if (!detector) {
    detector = (async () => {
      const mp: any = await import(/* @vite-ignore */ `${MP}/vision_bundle.js`)  // .js: o servidor do app Android não conhece .mjs
      const arquivos = await mp.FilesetResolver.forVisionTasks(`${MP}/wasm`)
      return mp.FaceDetector.createFromOptions(arquivos, {
        baseOptions: { modelAssetPath: `${MP}/blaze_face_short_range.tflite`, delegate: 'CPU' },
        runningMode: 'VIDEO', minDetectionConfidence: 0.6 })
    })()
    detector.catch(() => { detector = null })
  }
  return detector
}

/** Rosto principal do quadro: giro (+ = virou para a ESQUERDA da pessoa, imagem crua) e largura relativa. */
function lerRosto(det: any, v: HTMLVideoElement): { giro: number; largura: number } | null {
  const r = det.detectForVideo(v, performance.now())
  const faces = (r?.detections ?? []).filter((f: any) => f.keypoints?.length >= 3)
  if (!faces.length) return null
  const f = faces.reduce((a: any, b: any) => ((b.boundingBox?.width ?? 0) > (a.boundingBox?.width ?? 0) ? b : a))
  const W = v.videoWidth || 1, H = v.videoHeight || 1
  const [o1, o2, nariz] = f.keypoints
  const olhos = Math.hypot((o2.x - o1.x) * W, (o2.y - o1.y) * H) || 1
  return { giro: ((nariz.x - (o1.x + o2.x) / 2) * W) / olhos, largura: (f.boundingBox?.width ?? 0) / W }
}

function Captura({ finalidade, aceite, tipo, tablet, rh, onFim }: { finalidade: 'CADASTRO' | 'MARCACAO'; aceite?: boolean; tipo?: string
  rh?: number  // cadastro presencial pelo RH: o id do colaborador que está na frente da câmera
  tablet?: string  // código do tablet da empresa: identifica quem é, sem login; a câmera fica aberta para a próxima pessoa
  onFim: (r: Resposta | null, erro?: string) => void }) {
  const video = useRef<HTMLVideoElement>(null)
  const [etapa, setEtapa] = useState('PREPARANDO')
  const [dica, setDica] = useState('Abrindo a câmera…')
  const [medida, setMedida] = useState('')

  useEffect(() => {
    const vivo = { current: true }  // por execução do efeito (o modo estrito do React roda o efeito duas vezes)
    const espera = (ms: number) => new Promise(r => setTimeout(r, ms))
    const sair = (r: Resposta | null, erro?: string) => { if (vivo.current) { vivo.current = false; onFim(r, erro) } }
    const limite = <T,>(p: Promise<T>, ms: number, msg: string) =>
      Promise.race([p, new Promise<T>((_, falha) => setTimeout(() => falha(new Error(msg)), ms))])
    ;(async () => {
      try {
        if (!window.isSecureContext) throw new Error('A câmera só abre em endereço seguro (https:// ou localhost). No celular, use o endereço https do ambiente de teste.')
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('Este navegador não dá acesso à câmera')
        // câmera e desafio ao mesmo tempo
        const [s, d] = await Promise.all([
          limite(abrirCamera(), 45_000, 'A câmera não abriu. Confira a permissão da câmera (ícone na barra de endereço) e se outro programa não está usando a câmera.'),
          tablet ? doTablet(tablet, '/totem/desafio')
            : rh ? api<any>(`${F}/biometrias/desafio`, { body: { funcionario_id: rh } })
            : api<any>(`${F}/desafios`, { body: { finalidade } })])
        if (!vivo.current) return
        const v = video.current!
        if (v.srcObject !== s) v.srcObject = s
        await v.play().catch(() => undefined)
        for (let i = 0; i < 40 && !v.videoWidth; i++) await espera(50)
        const canvas = document.createElement('canvas')
        const foto = () => {
          canvas.width = 480; canvas.height = Math.round(480 * (v.videoHeight || 360) / (v.videoWidth || 480))
          canvas.getContext('2d')!.drawImage(v, 0, 0, canvas.width, canvas.height)
          return canvas.toDataURL('image/jpeg', 0.75)
        }
        const quadros: string[] = []
        const nFrente = d.quadros_frente ?? 3
        const det = await Promise.race([carregarDetector().catch(() => null), espera(2500).then(() => null)])
        if (det) {
          // guiado pelo MediaPipe: fotografa quando o rosto está de frente, quando virou de fato e quando voltou.
          // O giro é medido em relação ao "de frente" da própria pessoa (cada rosto e câmera têm um zero diferente).
          const FRENTE = 0.35, VIROU = 0.30, VOLTOU = 0.15, fim = performance.now() + 15_000
          const sinal = d.acao === 'ESQUERDA' ? 1 : -1
          let fase = 'FRENTE', ultima = 0, viradas = 0, base = 0
          const bases: number[] = []
          setEtapa('FRENTE'); setDica(INSTRUCAO.FRENTE)
          while (vivo.current && performance.now() < fim) {
            await espera(40)
            const r = lerRosto(det, v)
            if (!r) { setDica(fase === 'FRENTE' || fase === 'VOLTA' ? 'Não encontrei o rosto: olhe para a câmera, com luz no rosto' : 'Vire um pouco menos'); continue }
            const rel = fase === 'FRENTE' ? r.giro : r.giro - base
            setMedida(`${fase === 'FRENTE' ? 'giro' : 'virada'} ${rel >= 0 ? '+' : ''}${rel.toFixed(2)}`)
            if (r.largura < 0.16) { setDica('Aproxime o rosto da câmera'); continue }
            const agora = performance.now()
            if (fase === 'FRENTE') {
              setDica(INSTRUCAO.FRENTE)
              if (Math.abs(r.giro) < FRENTE && agora - ultima > 130) {
                quadros.push(foto()); ultima = agora; bases.push(r.giro)
                if (quadros.length >= nFrente) {
                  base = bases.reduce((a, b) => a + b, 0) / bases.length
                  fase = d.acao; setEtapa(d.acao); setDica(INSTRUCAO[d.acao])
                }
              }
            } else if (fase === d.acao) {
              setDica(INSTRUCAO[d.acao])
              const certo = sinal * (r.giro - base) >= VIROU
              if (certo && agora - ultima > 90) {
                quadros.push(foto()); ultima = agora; viradas++
                if (viradas >= 2) { fase = 'VOLTA'; setEtapa('VOLTA'); setDica(INSTRUCAO.VOLTA) }
              }
            } else if (Math.abs(r.giro - base) < VOLTOU) { quadros.push(foto()); break }
          }
          if (!vivo.current) return
          if (quadros.length < 3) throw new Error('Não consegui ver o rosto. Fique de frente para a câmera, com luz no rosto, e tente de novo.')
        } else {
          // sem o detector (aparelho antigo ou ainda carregando): ~2,6 s por tempo
          setEtapa('FRENTE'); setDica(INSTRUCAO.FRENTE)
          await espera(350)
          for (let i = 0; i < nFrente; i++) { if (!vivo.current) return; quadros.push(foto()); await espera(170) }
          setEtapa(d.acao); setDica(INSTRUCAO[d.acao])
          await espera(450)
          for (let i = 0; i < 4; i++) { if (!vivo.current) return; quadros.push(foto()); await espera(220) }
          setEtapa('VOLTA'); setDica(INSTRUCAO.VOLTA)
          await espera(300)
          quadros.push(foto())
        }
        if (!vivo.current) return
        setEtapa('ENVIANDO'); setDica(INSTRUCAO.ENVIANDO)
        const corpo: any = { nonce: d.nonce, quadros }
        if (finalidade === 'CADASTRO') corpo.aceite_termo = !!aceite
        if (finalidade === 'MARCACAO' && tipo) corpo.tipo_batida = tipo
        const r: Resposta = tablet ? await doTablet(tablet, '/totem/marcar', corpo)
          : rh ? await api(`${F}/biometrias/cadastrar`, { body: { ...corpo, funcionario_id: rh } })
          : await api(`${F}/${finalidade === 'CADASTRO' ? 'cadastro' : 'marcar'}`, { body: corpo })
        sair(r)
      } catch (e: any) {
        const msg = e?.name === 'NotAllowedError' ? 'Permissão da câmera negada. Libere a câmera para este site e tente de novo.' : e?.message
        sair(null, msg || 'Falha na captura')
      }
    })()
    return () => { vivo.current = false; soltarCamera(!!tablet) }
  }, [finalidade, aceite, tipo, tablet, rh, onFim])

  const passos = ['FRENTE', 'GIRO', 'VOLTA']
  const atual = etapa === 'FRENTE' ? 0 : etapa === 'ESQUERDA' || etapa === 'DIREITA' ? 1 : etapa === 'VOLTA' ? 2 : etapa === 'ENVIANDO' ? 3 : -1
  const seta = etapa === 'ESQUERDA' ? 'facial-guia esquerda' : etapa === 'DIREITA' ? 'facial-guia direita' : 'facial-guia'
  return <div className="facial-captura">
    <div className="facial-video">
      <video ref={video} playsInline muted />
      <div className={seta} />
    </div>
    <p className="facial-instrucao">{dica}</p>
    <div className="facial-passos">{passos.map((p, i) => <span key={p} className={i < atual ? 'feito' : i === atual ? 'atual' : ''} />)}</div>
    {medida && <p className="muted facial-medida">{medida}</p>}
  </div>
}

// ---- rótulos da jornada ------------------------------------------------------------------------------------------
const BATIDA: Record<string, string> = {
  ENTRADA: 'Entrada', SAIDA_ALMOCO: 'Saída para o almoço', VOLTA_ALMOCO: 'Volta do almoço', SAIDA: 'Saída', EXTRA: 'Batida extra',
}
const PEDIDO: Record<string, [string, string]> = {  // estado do reajuste → rótulo e classe de .status
  COM_GESTOR: ['Com o gestor', 'ABERTO'], ENVIADA: ['Com o RH', 'ABERTO'], EM_ANALISE: ['Em análise no RH', 'ABERTO'],
  COMPLEMENTACAO: ['RH pediu complemento', 'ABERTO'], DEFERIDA: ['Aprovado', 'APROVADO'], INDEFERIDA: ['Recusado', 'CANCELADO'],
}
const Pedido = ({ e }: { e: string }) => {
  const [rotulo, cls] = PEDIDO[e] ?? [e, '']
  return <span className={`status ${cls}`}>{rotulo}</span>
}
const diaSemana = (s: string) => new Date(`${s}T12:00:00`).toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit' })

type Slot = { tipo: string; rotulo: string; hora: string | null; origem: string | null; estado: string | null
  justificativa_id: number | null; parecer: string | null; intervalo_real: number | null; pode_pedir: boolean }

/** Uma batida do dia: hora pelo rosto, pedido de reajuste com o estado, ou "+" para pedir a batida esquecida. */
function Batida({ b, onMais }: { b: Slot; onMais?: () => void }) {
  if (b.origem === 'ROSTO') return <span className="fp-hora">{hora(b.hora)}</span>
  if (b.origem === 'REAJUSTE' && !b.pode_pedir) return <span className="fp-reajuste" title={b.parecer ?? ''}>{hora(b.hora)} <Pedido e={b.estado!} /></span>
  return <span className="fp-falta">{b.origem === 'REAJUSTE' && <Pedido e={b.estado!} />}
    {onMais ? <button className="fp-mais" title={`Pedir reajuste: ${b.rotulo}`} aria-label={`Pedir reajuste: ${b.rotulo}`} onClick={onMais}>+</button> : '—'}</span>
}

function PedirReajuste({ data, b, onFechar, onFeito }: { data: string; b: Slot; onFechar: () => void; onFeito: (m: string) => void }) {
  const [h, setH] = useState('')
  const [motivo, setMotivo] = useState('')
  const [erro, setErro] = useState('')
  const enviar = async () => {
    try {
      await api('/folha/portal/justificativas', { body: { tipo: 'ESQUECIMENTO', data, tipo_batida: b.tipo,
        hora_marcacao: `${data}T${h}:00`, motivo, enviar: true } })
      onFeito(`Pedido de ${b.rotulo.toLowerCase()} enviado. Ele passa pelo gestor da sua área e depois pelo RH.`)
    } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={`Pedir reajuste — ${b.rotulo}`} onFechar={onFechar} estreito>
    <p className="muted">{dataBR(data)}. Informe a hora em que a batida deveria ter acontecido e o motivo. O pedido vai para o gestor da sua área aprovar e, depois, para o RH.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label>Hora da batida<input type="time" value={h} onChange={e => setH(e.target.value)} required /></label>
      <label>Motivo<textarea rows={3} value={motivo} onChange={e => setMotivo(e.target.value)} placeholder="Ex.: esqueci de bater ao chegar, cheguei às 8h com o cliente" /></label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Voltar</button>
      <button className="primario" disabled={!h || motivo.trim().length < 10} onClick={enviar}>Enviar ao gestor</button></div>
  </Modal>
}

function GradeDias({ dias, onMais }: { dias: any[]; onMais?: (data: string, b: Slot) => void }) {
  return <div className="tabela"><table className="fp-grade"><thead><tr><th>{dias[0]?.rotulo ? 'Colaborador' : 'Dia'}</th>{['Entrada', 'Saída almoço', 'Volta almoço', 'Saída'].map(t => <th key={t}>{t}</th>)}</tr></thead><tbody>
    {dias.map(d => <tr key={d.data}><td>{d.rotulo ?? diaSemana(d.data)}</td>
      {d.batidas.map((b: Slot) => <td key={b.tipo}><Batida b={b} onMais={onMais && b.pode_pedir ? () => onMais(d.data, b) : undefined} /></td>)}</tr>)}
  </tbody></table></div>
}

// ---- Meu espaço: meu ponto facial ----------------------------------------------------------------------------------
export function MeuPontoFacial() {
  const [m, setM] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [aceite, setAceite] = useState(false)
  const [captura, setCaptura] = useState<null | 'CADASTRO' | 'MARCACAO'>(null)
  const [tipo, setTipo] = useState('')
  const [resposta, setResposta] = useState<any>(null)
  const [reajuste, setReajuste] = useState<null | { data: string; b: Slot }>(null)
  const [exclusao, setExclusao] = useState(false)
  const [motivoExc, setMotivoExc] = useState('')

  const carregar = useCallback(() => {
    api(`${F}/meu`).then(d => { setM(d); setErro(''); setTipo(d.hoje?.proxima && d.hoje.proxima !== 'EXTRA' ? d.hoje.proxima : '') })
      .catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar(); carregarDetector().catch(() => undefined) }, [carregar])
  const fim = useCallback((r: any, e?: string) => {
    setCaptura(null); setResposta(r); setErro(e ?? ''); carregar()
  }, [carregar])

  const topo = <div className="topo"><h1>Ponto facial</h1><span className="status ABERTO">Piloto</span></div>
  if (!m) return <>{topo}{erro && <div className="erro">{erro}</div>}</>
  if (!m.ativo) return <>{topo}<div className="vazio">O piloto do ponto facial está desligado neste ambiente.</div></>
  if (!m.vinculado) return <>{topo}<div className="aviso">{m.aviso}</div></>
  const aprovado = resposta && (resposta.resultado === 'APROVADA' || resposta.resultado === 'CADASTRADA')
  const hoje = m.hoje
  const voltaPrevista = hoje?.proxima === 'VOLTA_ALMOCO' && hoje.volta_prevista
  return <>
    {topo}
    <p className="muted">{m.funcionario.nome} · matrícula {m.funcionario.matricula}. A hora válida é a do relógio de ponto (REP), não a do seu aparelho.</p>
    {erro && <div className="erro">{erro}</div>}
    {ok && <div className="ok">{ok}</div>}
    {resposta && <div className={aprovado ? 'ok' : 'erro'}>
      <b>{resposta.rotulo_batida && aprovado ? `${resposta.rotulo_batida} registrada` : (RESULTADO[resposta.resultado]?.[0] ?? resposta.resultado)}.</b>{' '}
      {resposta.ponto ? <>Às <b>{hora(resposta.ponto.hora_rep)}</b>, NSR {resposta.ponto.nsr}, comprovante {resposta.ponto.comprovante_ref}.</> : resposta.mensagem}
      {resposta.distancia != null && <> Distância do rosto: {similaridade(resposta)}.</>}
    </div>}
    {resposta?.aviso && <div className="aviso">{resposta.aviso}</div>}
    {m.gestor && <a className="card fp-gestor" href="/folha/ponto-facial/minha-area">
      <b>Ponto da minha área</b><span>{m.pendentes_gestor ? `${m.pendentes_gestor} pedido(s) de reajuste aguardando você` : 'Equipe, tempo de almoço e indicadores'}</span></a>}

    {captura ? <div className="card facial-cartao">
      {captura === 'MARCACAO' && <p className="fp-qual">{BATIDA[tipo || hoje.proxima]}</p>}
      <Captura finalidade={captura} aceite={aceite} tipo={captura === 'MARCACAO' ? tipo || undefined : undefined} onFim={fim} />
      <div className="botoes"><button onClick={() => fim(null, 'Captura cancelada')}>Cancelar</button></div>
    </div> : !m.cadastrado ? <div className="card facial-cartao">
      <h2>Cadastrar meu rosto</h2>
      {m.pode_cadastrar ? <>
        <p className="facial-termo">{m.termo}</p>
        <label className="facial-aceite"><input type="checkbox" checked={aceite} onChange={e => setAceite(e.target.checked)} /> Li e autorizo o uso da minha biometria facial para o ponto</label>
        <p className="muted">Fique num lugar iluminado, sem boné nem óculos escuros. Vamos pedir para olhar de frente e virar o rosto para os lados.</p>
        <div className="botoes"><button className="primario" disabled={!aceite} onClick={() => { setResposta(null); setCaptura('CADASTRO') }}>Abrir a câmera e cadastrar</button></div>
      </> : <div className="aviso">O seu cadastro facial foi excluído pelo RH. Para cadastrar de novo, peça ao RH para liberar.</div>}
    </div> : <div className="card fp-hoje">
      <div className="fp-hoje-topo"><h2>Hoje</h2><span className="muted">Almoço de {hoje.intervalo.minutos} min ({hoje.intervalo.origem})</span></div>
      <div className="fp-slots">{hoje.batidas.map((b: Slot) => <div key={b.tipo} className={`fp-slot${b.tipo === hoje.proxima ? ' proxima' : ''}`}>
        <span className="fp-slot-rotulo">{b.rotulo}</span>
        <Batida b={b} onMais={b.pode_pedir ? () => setReajuste({ data: hoje.data, b }) : undefined} />
        {b.intervalo_real != null && <span className="muted fp-slot-obs">almoço de {b.intervalo_real} min</span>}
      </div>)}</div>
      {voltaPrevista && <p className="fp-volta">Volta do almoço prevista às <b>{hora(hoje.volta_prevista)}</b>.</p>}
      {m.bloqueado && <div className="aviso">Muitas tentativas recusadas seguidas. Aguarde 15 minutos ou use o relógio físico.</div>}
      {!m.pessoal ? <p className="fp-volta">O ponto é batido no <b>tablet da empresa</b>: toque em “Bater ponto” e olhe para a câmera.</p> :
      <div className="fp-bater">
        <label>Batida<select value={tipo} onChange={e => setTipo(e.target.value)}>
          {hoje.proxima === 'EXTRA' && <option value="">Batida extra (as 4 de hoje já foram feitas)</option>}
          {['ENTRADA', 'SAIDA_ALMOCO', 'VOLTA_ALMOCO', 'SAIDA'].map(t => <option key={t} value={t}>{BATIDA[t]}{t === hoje.proxima ? ' (próxima)' : ''}</option>)}
        </select></label>
        <button className="primario facial-bater" disabled={m.bloqueado} onClick={() => { setResposta(null); setOk(''); setCaptura('MARCACAO') }}>Bater ponto com o rosto</button>
      </div>}
      <p className="muted">Esqueceu uma batida? Use o <b>+</b> no horário que faltou: o pedido vai para o gestor da sua área e depois para o RH.</p>
    </div>}

    {m.cadastrado && m.dias?.length > 0 && <>
      <h2>Últimos dias</h2>
      <GradeDias dias={m.dias} onMais={(data, b) => setReajuste({ data, b })} />
    </>}

    <h2>Minhas tentativas</h2>
    <div className="tabela"><table><thead><tr><th>Quando</th><th>Tipo</th><th>Resultado</th><th>Distância do rosto</th></tr></thead><tbody>
      {m.tentativas.map((t: any) => <tr key={t.id}><td>{dataBR(t.quando)} {hora(t.quando)}</td>
        <td>{t.finalidade === 'CADASTRO' ? 'Cadastro' : BATIDA[t.tipo_batida] ?? 'Ponto'}</td><td><Resultado r={t.resultado} /></td><td>{similaridade(t)}</td></tr>)}
    </tbody></table>{!m.tentativas.length && <div className="vazio">Nenhuma tentativa ainda.</div>}</div>
    {m.cadastrado && <p className="muted fp-lgpd">Quer deixar de usar o rosto? <button className="link" onClick={() => setExclusao(true)}>Pedir ao RH a exclusão da minha biometria</button></p>}

    {reajuste && <PedirReajuste data={reajuste.data} b={reajuste.b} onFechar={() => setReajuste(null)}
      onFeito={msg => { setReajuste(null); setOk(msg); carregar() }} />}
    {exclusao && <Modal titulo="Pedir exclusão da biometria" onFechar={() => setExclusao(false)} estreito>
      <p>O RH recebe o pedido e exclui o seu cadastro facial. Até lá, ele continua ativo. Você pode registrar o ponto pelo relógio físico ou com o RH.</p>
      <label>Motivo<input value={motivoExc} onChange={e => setMotivoExc(e.target.value)} placeholder="Ex.: prefiro usar o relógio físico" /></label>
      <div className="botoes"><button onClick={() => setExclusao(false)}>Voltar</button>
        <button className="primario" disabled={motivoExc.trim().length < 5} onClick={async () => {
          try { const r: any = await api(`${F}/meu/pedir-exclusao`, { body: { motivo: motivoExc } }); setExclusao(false); setOk(r.mensagem) } catch (e: any) { setErro(e.message); setExclusao(false) }
        }}>Enviar ao RH</button></div>
    </Modal>}
  </>
}

// ---- Gestor da área: reajustes, equipe hoje, tempo de almoço e indicadores ----------------------------------------
function Indicadores({ linhas }: { linhas: any[] }) {
  if (!linhas.length) return <div className="vazio">Sem dados no período.</div>
  return <div className="tabela"><table><thead><tr><th>Área</th><th className="num">Colaboradores</th><th className="num">Com rosto</th>
    <th className="num">Batidas</th><th className="num">Esquecimentos</th><th className="num">Taxa de esquecimento</th>
    <th className="num">Aprovados gestor</th><th className="num">Recusados gestor</th><th className="num">Aprovados RH</th>
    <th className="num">Almoço curto</th><th className="num">Rosto recusado</th></tr></thead><tbody>
    {linhas.map(i => <tr key={i.departamento_id}><td>{i.departamento}</td><td className="num">{i.colaboradores}</td><td className="num">{i.com_rosto}</td>
      <td className="num">{i.batidas}</td><td className="num">{i.reajustes}{i.com_gestor ? <span className="muted"> ({i.com_gestor} pendente)</span> : null}</td>
      <td className="num"><b>{String(i.taxa_esquecimento).replace('.', ',')}%</b></td><td className="num">{i.aprovados_gestor}</td>
      <td className="num">{i.recusados_gestor}</td><td className="num">{i.deferidos_rh}</td><td className="num">{i.intervalos_curtos}</td><td className="num">{i.recusas}</td></tr>)}
  </tbody></table></div>
}

// claude-2 — jornada por área: atrasos, horas a mais, limite de 2h, banco de horas, absenteísmo e pontualidade
const hm = (min: number | null | undefined) => {
  if (min == null) return '—'
  const m = Math.abs(Math.round(min)); return `${min < 0 ? '-' : ''}${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}`
}
const pct = (v: number | null | undefined) => (v == null ? '—' : `${String(v).replace('.', ',')}%`)
function IndicadoresJornada({ linhas }: { linhas: any[] }) {
  if (!linhas.length) return null
  return <div className="tabela"><table><thead><tr><th>Área</th><th className="num">Dias com atraso</th><th className="num">Tempo de atraso</th>
    <th className="num">Horas a mais</th><th className="num">Acima do limite (2h)</th><th className="num">Banco de horas</th><th className="num">Faltas</th>
    <th className="num">Absenteísmo</th><th className="num">Pontualidade</th><th className="num">Horas extras ÷ previstas</th><th className="num">Sem jornada</th></tr></thead><tbody>
    {linhas.map(i => <tr key={i.departamento_id}><td>{i.departamento}</td>
      <td className={`num ${i.atrasos ? 'vencido' : ''}`}>{i.atrasos}</td><td className={`num ${i.min_atraso ? 'vencido' : ''}`}>{hm(i.min_atraso)}</td>
      <td className="num">{hm(i.min_extra)}</td><td className={`num ${i.acima_limite ? 'vencido' : ''}`}>{i.acima_limite}</td>
      <td className={`num ${i.saldo_banco < 0 ? 'vencido' : ''}`}>{hm(i.saldo_banco)}</td><td className={`num ${i.faltas ? 'vencido' : ''}`}>{i.faltas}</td>
      <td className="num">{pct(i.absenteismo)}</td><td className="num">{pct(i.pontualidade)}</td><td className="num">{pct(i.taxa_extras)}</td>
      <td className={`num ${i.sem_jornada ? 'vencido' : ''}`}>{i.sem_jornada}</td></tr>)}
  </tbody></table></div>
}

// claude-2 — jornada por colaborador (RH): o que passou do horário fica em vermelho; o dia a dia abre na linha
function JornadaColaboradores({ periodo, setErro }: { periodo: { de: string; ate: string }; setErro: (e: string) => void }) {
  const [lista, setLista] = useState<any[]>([])
  const [aberto, setAberto] = useState<number | null>(null)
  useEffect(() => { api<any[]>(`${F}/jornada?de=${periodo.de}&ate=${periodo.ate}`).then(setLista).catch(e => setErro(e.message)) }, [periodo, setErro])
  return <>
    <p className="muted">A jornada de cada pessoa vem da escala dela, definida pelo RH em <a href="/folha/escalas">Escalas e jornadas</a> (horários, tolerância e se usa banco de horas). Passar da jornada vai para o banco de horas quando a escala tem banco; senão, conta como hora extra. Atrasos descontam do banco (ou contam como atraso). Mais de 2h a mais por dia fica acima do limite legal. É uma prévia: a apuração oficial do mês continua em Ponto eletrônico.</p>
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Cargo</th><th>Jornada</th><th className="num">Previsto</th><th className="num">Trabalhado</th>
      <th className="num">Atrasos</th><th className="num">Horas a mais</th><th className="num">Acima do limite</th><th className="num">Saldo</th><th className="num">Faltas</th><th className="num">Pontualidade</th></tr></thead><tbody>
      {lista.map(c => <Fragment key={c.funcionario_id}>
        <tr className={c.atraso || c.acima_limite || c.faltas ? 'alerta' : ''} onClick={() => setAberto(aberto === c.funcionario_id ? null : c.funcionario_id)} style={{ cursor: 'pointer' }}>
          <td>{c.nome} <span className="muted">({c.matricula}){c.departamento ? ` · ${c.departamento}` : ''}</span></td><td>{c.cargo ?? '—'}</td>
          <td>{c.sem_jornada ? <a className="vencido" href="/folha/escalas">Sem jornada definida</a> : <>{c.escala}{c.banco ? <span className="muted"> · banco de horas</span> : null}</>}</td>
          <td className="num">{hm(c.previsto)}</td><td className="num">{hm(c.trabalhado)}</td>
          <td className={`num ${c.atraso ? 'vencido' : ''}`}>{c.atrasos ? `${c.atrasos}× · ${hm(c.atraso)}` : '—'}</td>
          <td className="num">{c.extra ? hm(c.extra) : '—'}</td><td className={`num ${c.acima_limite ? 'vencido' : ''}`}>{c.acima_limite ? hm(c.acima_limite) : '—'}</td>
          <td className={`num ${c.saldo < 0 ? 'vencido' : ''}`}>{c.sem_jornada ? '—' : hm(c.saldo)}{c.banco ? <span className="muted"> banco</span> : null}</td>
          <td className={`num ${c.faltas ? 'vencido' : ''}`}>{c.faltas || '—'}</td><td className="num">{pct(c.pontualidade)}</td></tr>
        {aberto === c.funcionario_id && <tr><td colSpan={11}>
          {c.dias.length ? <table><thead><tr><th>Dia</th><th className="num">Previsto</th><th className="num">Trabalhado</th><th className="num">Atraso na entrada</th><th className="num">Faltou</th><th className="num">A mais</th><th className="num">Acima do limite</th></tr></thead><tbody>
            {c.dias.map((d: any) => <tr key={d.data}><td>{dataBR(d.data)}{d.falta ? <span className="vencido"> · falta</span> : null}</td><td className="num">{hm(d.previsto)}</td><td className="num">{hm(d.trabalhado)}</td>
              <td className={`num ${d.entrada_atrasada ? 'vencido' : ''}`}>{d.entrada_atrasada ? hm(d.entrada_atrasada) : '—'}</td>
              <td className={`num ${d.atraso ? 'vencido' : ''}`}>{d.atraso ? hm(d.atraso) : '—'}</td><td className="num">{d.extra ? hm(d.extra) : '—'}</td>
              <td className={`num ${d.acima_limite ? 'vencido' : ''}`}>{d.acima_limite ? hm(d.acima_limite) : '—'}</td></tr>)}
          </tbody></table> : <span className="muted">Nenhum dia fora do horário no período.</span>}</td></tr>}
      </Fragment>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum colaborador ativo nas suas filiais.</div>}</div>
  </>
}

function RegrasAlmoco({ regras, rh, departamentos, onMudou, setErro }: { regras: any[]; rh: boolean; departamentos: any[]
  onMudou: () => void; setErro: (e: string) => void }) {
  const [form, setForm] = useState<any>(null)
  const [opc, setOpc] = useState<any>({ departamentos: [], cargos: [] })
  const [decidir, setDecidir] = useState<any>(null)
  const [parecer, setParecer] = useState('')
  useEffect(() => { api(`${F}/opcoes`).then(setOpc).catch(() => undefined) }, [])
  const deps = rh ? opc.departamentos : departamentos
  const enviar = async () => {
    try {
      await api(`${F}/regras`, { body: { departamento_id: form.departamento_id ? Number(form.departamento_id) : null,
        cargo_id: form.cargo_id ? Number(form.cargo_id) : null, minutos: Number(form.minutos), motivo: form.motivo } })
      setForm(null); onMudou()
    } catch (e: any) { setErro(e.message) }
  }
  const decide = async (aprovar: boolean) => {
    try { await api(`${F}/regras/${decidir.id}/decidir`, { body: { aprovar, parecer } }); setDecidir(null); setParecer(''); onMudou() } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="botoes" style={{ justifyContent: 'flex-start' }}><button onClick={() => setForm({ departamento_id: deps.length === 1 ? String(deps[0].id) : '', cargo_id: '', minutos: '60', motivo: '' })}>Propor tempo de almoço</button></div>
    <div className="tabela"><table><thead><tr><th>Área</th><th>Cargo</th><th className="num">Almoço</th><th>Situação</th><th>Motivo / parecer</th><th></th></tr></thead><tbody>
      {regras.map(r => <tr key={r.id}><td>{r.departamento}</td><td>{r.cargo}</td><td className="num">{r.minutos} min</td>
        <td><span className={`status ${r.estado === 'APROVADA' ? 'APROVADO' : r.estado === 'PENDENTE' ? 'ABERTO' : 'CANCELADO'}`}>{({ PENDENTE: 'Aguardando RH', APROVADA: 'Vigente', REPROVADA: 'Reprovada', SUBSTITUIDA: 'Substituída' } as any)[r.estado]}</span></td>
        <td>{r.motivo}{r.parecer && <div className="muted">RH: {r.parecer}</div>}</td>
        <td className="acoes">{rh && r.estado === 'PENDENTE' && <button className="pequeno" onClick={() => setDecidir(r)}>Decidir</button>}</td></tr>)}
    </tbody></table>{!regras.length && <div className="vazio">Nenhuma regra ainda: vale o almoço da escala do colaborador ou 60 minutos.</div>}</div>
    {form && <Modal titulo="Propor tempo de almoço" onFechar={() => setForm(null)} estreito>
      <p className="muted">Vale para a área e o cargo escolhidos (ex.: cargo Estagiário, 15 minutos). Passa a valer quando o RH aprovar.</p>
      <div className="form">
        <label>Área<select value={form.departamento_id} onChange={e => setForm({ ...form, departamento_id: e.target.value })}>
          {rh && <option value="">Todas as áreas</option>}{!rh && !form.departamento_id && <option value="">Escolha</option>}
          {deps.map((d: any) => <option key={d.id} value={d.id}>{d.descricao}</option>)}</select></label>
        <label>Cargo<select value={form.cargo_id} onChange={e => setForm({ ...form, cargo_id: e.target.value })}>
          <option value="">Todos os cargos</option>{opc.cargos.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label>Almoço (minutos)<input type="number" min={10} max={240} value={form.minutos} onChange={e => setForm({ ...form, minutos: e.target.value })} /></label>
        <label>Motivo<textarea rows={2} value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} placeholder="Ex.: estagiários de 6 horas, intervalo de 15 minutos" /></label>
      </div>
      <div className="botoes"><button onClick={() => setForm(null)}>Voltar</button>
        <button className="primario" disabled={(!rh && !form.departamento_id) || form.motivo.trim().length < 5} onClick={enviar}>Enviar ao RH</button></div>
    </Modal>}
    {decidir && <Modal titulo={`Tempo de almoço — ${decidir.departamento}`} onFechar={() => setDecidir(null)} estreito>
      <p>{decidir.cargo}: <b>{decidir.minutos} minutos</b>. {decidir.motivo}</p>
      <label>Parecer<input value={parecer} onChange={e => setParecer(e.target.value)} /></label>
      <div className="botoes"><button className="perigo" disabled={parecer.trim().length < 5} onClick={() => decide(false)}>Reprovar</button>
        <button className="primario" disabled={parecer.trim().length < 5} onClick={() => decide(true)}>Aprovar</button></div>
    </Modal>}
  </>
}

export function MinhaAreaPonto() {
  const [a, setA] = useState<any>(null)
  const [pedidos, setPedidos] = useState<any[]>([])
  const [regras, setRegras] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [decidir, setDecidir] = useState<any>(null)
  const [parecer, setParecer] = useState('')
  const carregar = useCallback(() => {
    Promise.all([api(`${F}/minha-area`), api('/folha/ponto/minha-area/justificativas'), api(`${F}/regras`)])
      .then(([x, p, r]) => { setA(x); setPedidos(p); setRegras(r); setErro('') }).catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar() }, [carregar])
  const decide = async (aprovar: boolean) => {
    try {
      await api(`/folha/ponto/minha-area/justificativas/${decidir.id}/decidir`, { body: { aprovar, parecer } })
      setDecidir(null); setParecer(''); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const topo = <div className="topo"><h1>Ponto da minha equipe</h1><span className="status ABERTO">Piloto</span></div>
  if (!a) return <>{topo}{erro && <div className="erro">{erro}</div>}</>
  if (!a.gestor) return <>{topo}<div className="vazio">Você não tem equipe: o RH define o responsável de cada área e o gestor imediato de cada colaborador (RH › Gestor imediato).</div></>
  const pendentes = pedidos.filter(p => p.estado === 'COM_GESTOR')
  return <>
    {topo}
    <p className="muted">{[a.departamentos.map((d: any) => d.descricao).join(', '), a.equipe_direta ? `${a.equipe_direta} colaborador(es) com você como gestor imediato` : ''].filter(Boolean).join(' · ')}</p>
    {erro && <div className="erro">{erro}</div>}
    <h2>Reajustes para aprovar {pendentes.length > 0 && <span className="status ABERTO">{pendentes.length}</span>}</h2>
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Batida</th><th>Dia e hora pedidos</th><th>Motivo</th><th></th></tr></thead><tbody>
      {pendentes.map(p => <tr key={p.id}><td>{p.funcionario}</td><td>{BATIDA[p.tipo_batida] ?? p.tipo}</td>
        <td>{dataBR(p.data)} {hora(p.hora_marcacao)}</td><td>{p.motivo}</td>
        <td className="acoes"><button className="pequeno" onClick={() => setDecidir(p)}>Decidir</button></td></tr>)}
    </tbody></table>{!pendentes.length && <div className="vazio">Nenhum reajuste aguardando você.</div>}</div>

    <h2>Equipe hoje</h2>
    <GradeDias dias={a.equipe.map((e: any) => ({ data: String(e.funcionario_id), rotulo: `${e.nome}${e.cargo ? ` · ${e.cargo}` : ''}${e.direto ? ' (direto)' : ''}`, batidas: e.batidas }))} />

    {a.departamentos.length > 0 && <><h2>Tempo de almoço da área</h2>
    <RegrasAlmoco regras={regras} rh={false} departamentos={a.departamentos} onMudou={carregar} setErro={setErro} /></>}

    <h2>Indicadores do mês (áreas da equipe)</h2>
    <Indicadores linhas={a.indicadores} />
    <h3>Jornada da equipe</h3><IndicadoresJornada linhas={a.indicadores} />{/* claude-2 */}

    <h2>Decididos por mim</h2>
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Batida</th><th>Dia e hora</th><th>Situação</th><th>Meu parecer</th></tr></thead><tbody>
      {pedidos.filter(p => p.estado !== 'COM_GESTOR').map(p => <tr key={p.id}><td>{p.funcionario}</td><td>{BATIDA[p.tipo_batida] ?? p.tipo}</td>
        <td>{dataBR(p.data)} {hora(p.hora_marcacao)}</td><td><Pedido e={p.estado} /></td><td>{p.gestor_parecer}</td></tr>)}
    </tbody></table>{!pedidos.some(p => p.estado !== 'COM_GESTOR') && <div className="vazio">Nenhum pedido decidido ainda.</div>}</div>

    {decidir && <Modal titulo={`Reajuste — ${decidir.funcionario}`} onFechar={() => setDecidir(null)} estreito>
      <p><b>{BATIDA[decidir.tipo_batida]}</b> em {dataBR(decidir.data)} às <b>{hora(decidir.hora_marcacao)}</b>.</p>
      <p className="muted">Motivo do colaborador: {decidir.motivo}</p>
      <label>Seu parecer (vai junto para o RH)<textarea rows={3} value={parecer} onChange={e => setParecer(e.target.value)} placeholder="Ex.: confirmo, estava comigo na reunião das 8h" /></label>
      <div className="botoes"><button className="perigo" disabled={parecer.trim().length < 5} onClick={() => decide(false)}>Recusar</button>
        <button className="primario" disabled={parecer.trim().length < 5} onClick={() => decide(true)}>Aprovar e enviar ao RH</button></div>
    </Modal>}
  </>
}

// ---- RH: gestão do ponto facial ------------------------------------------------------------------------------------
function Miniatura({ id }: { id: number }) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    let u = ''
    const h: Record<string, string> = {}
    const t = getToken(), c = getColigada(), f = getFilial()
    if (t) h.Authorization = `Bearer ${t}`
    if (c) h['X-Coligada-Id'] = c
    if (f) h['X-Filial-Id'] = f
    fetch(`/api${F}/tentativas/${id}/foto`, { headers: h }).then(r => (r.ok ? r.blob() : null))
      .then(b => { if (b) { u = URL.createObjectURL(b); setUrl(u) } }).catch(() => undefined)
    return () => { if (u) URL.revokeObjectURL(u) }
  }, [id])
  return url ? <img className="facial-mini" src={url} alt="Miniatura da tentativa" /> : <span className="muted">—</span>
}

export function GestaoPontoFacial() {
  // claude-2 — aba 'jornada' (jornada e banco de horas por colaborador)
  const [aba, setAba] = useState<'indicadores' | 'jornada' | 'almoco' | 'cadastros' | 'tentativas' | 'tablets'>(() => new URLSearchParams(window.location.search).get('aba') === 'tablets' ? 'tablets' : 'indicadores')
  const [bios, setBios] = useState<any[]>([])
  const [ts, setTs] = useState<any[]>([])
  const [regras, setRegras] = useState<any[]>([])
  const [ind, setInd] = useState<any[]>([])
  const [periodo, setPeriodo] = useState({ de: hoje().slice(0, 8) + '01', ate: hoje() })
  const [erro, setErro] = useState('')
  const [revogar, setRevogar] = useState<any>(null)
  const [motivo, setMotivo] = useState('')
  const [liberar, setLiberar] = useState(false)
  const carregar = useCallback(() => {
    Promise.all([api(`${F}/biometrias`), api(`${F}/tentativas`), api(`${F}/regras`), api(`${F}/indicadores?de=${periodo.de}&ate=${periodo.ate}`)])
      .then(([b, t, r, i]) => { setBios(b); setTs(t); setRegras(r); setInd(i); setErro('') }).catch(e => setErro(e.message))
  }, [periodo])
  useEffect(() => { carregar() }, [carregar])
  const confirmar = async () => {
    try {
      await api(`${F}/biometrias/${revogar.id}/revogar`, { body: { motivo, liberar_recadastro: liberar } })
      setRevogar(null); setMotivo(''); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const pendRegras = regras.filter(r => r.estado === 'PENDENTE').length
  return <>
    <div className="topo"><h1>Ponto facial — gestão</h1><span className="status ABERTO">Piloto</span></div>
    <p className="muted">Os reajustes aprovados pelos gestores chegam ao RH em <a href="/folha/ponto/justificativas">Justificativas de ponto</a>.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="abas">
      {([['indicadores', 'Indicadores por área'], ['jornada', 'Jornada e banco de horas'], ['almoco', `Tempo de almoço${pendRegras ? ` (${pendRegras})` : ''}`], ['cadastros', 'Cadastros'], ['tentativas', 'Tentativas'], ['tablets', 'Tablets']] as const)
        .map(([k, r]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}
    </div>
    {aba === 'indicadores' && <>
      <div className="filtros"><label>De<input type="date" value={periodo.de} onChange={e => setPeriodo({ ...periodo, de: e.target.value })} /></label>
        <label>Até<input type="date" value={periodo.ate} onChange={e => setPeriodo({ ...periodo, ate: e.target.value })} /></label></div>
      <Indicadores linhas={ind} />
      <h3>Jornada: atrasos, horas a mais e banco de horas</h3><IndicadoresJornada linhas={ind} />{/* claude-2 */}
      <p className="muted">Taxa de esquecimento = pedidos de reajuste ÷ (batidas pelo rosto + pedidos). Almoço curto = volta antes do tempo da regra. Absenteísmo = faltas ÷ dias previstos. Pontualidade = dias com entrada no horário (com a tolerância da escala) ÷ dias trabalhados. Acima do limite = dias com mais de 2h a mais (CLT art. 59).</p>
    </>}
    {aba === 'jornada' && <>{/* claude-2 */}
      <div className="filtros"><label>De<input type="date" value={periodo.de} onChange={e => setPeriodo({ ...periodo, de: e.target.value })} /></label>
        <label>Até<input type="date" value={periodo.ate} onChange={e => setPeriodo({ ...periodo, ate: e.target.value })} /></label></div>
      <JornadaColaboradores periodo={periodo} setErro={setErro} /></>}
    {aba === 'tablets' && <Tablets setErro={setErro} />}
    {aba === 'almoco' && <RegrasAlmoco regras={regras} rh departamentos={[]} onMudou={carregar} setErro={setErro} />}
    {aba === 'cadastros' && <CadastrosRH bios={bios} setErro={setErro} onMudou={carregar}
      onRevogar={(bio, lib) => { setRevogar(bio); setLiberar(lib) }} />}
    {aba === 'tentativas' && <div className="tabela"><table><thead><tr><th>Quando</th><th>Colaborador</th><th>Batida</th><th>Resultado</th><th>Distância</th><th>Quem estava na câmera</th></tr></thead><tbody>
      {ts.map(t => <tr key={t.id}><td>{dataBR(t.quando)} {hora(t.quando)}{t.pelo_tablet && <div className="muted">no tablet</div>}</td><td>{t.funcionario}</td>
        <td>{t.finalidade === 'CADASTRO' ? 'Cadastro' : BATIDA[t.tipo_batida] ?? '—'}{t.intervalo_real != null && <div className="muted">almoço {t.intervalo_real} de {t.intervalo_previsto} min</div>}</td>
        <td><Resultado r={t.resultado} /><div className="muted">{t.mensagem}</div></td>
        <td>{similaridade(t)}</td><td>{t.tem_foto ? <Miniatura id={t.id} /> : '—'}</td></tr>)}
    </tbody></table>{!ts.length && <div className="vazio">Nenhuma tentativa ainda.</div>}</div>}
    {revogar && <Modal titulo={revogar.estado === 'ATIVA' ? 'Excluir biometria' : 'Liberar novo cadastro'} onFechar={() => setRevogar(null)} estreito>
      <p>{revogar.funcionario}: {revogar.estado === 'ATIVA' ? 'o vetor do rosto é apagado.' : 'o colaborador poderá cadastrar o rosto de novo.'}</p>
      {revogar.estado === 'ATIVA' && <label className="facial-aceite"><input type="checkbox" checked={liberar} onChange={e => setLiberar(e.target.checked)} /> Liberar um novo cadastro (ex.: cadastro ruim, troca de aparelho)</label>}
      <label>Motivo<input value={motivo} onChange={e => setMotivo(e.target.value)} placeholder="Ex.: pedido do colaborador, cadastro com pouca luz" /></label>
      <div className="botoes"><button onClick={() => setRevogar(null)}>Voltar</button>
        <button className="primario" disabled={motivo.trim().length < 3} onClick={confirmar}>Confirmar</button></div>
    </Modal>}
  </>
}

// ---- RH: cadastro presencial do rosto (o colaborador na frente da câmera; não precisa de usuário no ERP) ---------------
function CadastrosRH({ bios, setErro, onMudou, onRevogar }: { bios: any[]; setErro: (e: string) => void; onMudou: () => void
  onRevogar: (bio: any, liberar: boolean) => void }) {
  const [lista, setLista] = useState<any[]>([])
  const [busca, setBusca] = useState('')
  const [quem, setQuem] = useState<any>(null)
  const carregar = useCallback(() => {
    api(`${F}/colaboradores${busca.trim() ? `?busca=${encodeURIComponent(busca.trim())}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [busca, setErro])
  useEffect(() => { const t = setTimeout(carregar, 250); return () => clearTimeout(t) }, [carregar])
  const cadastrado = useCallback(() => { carregar(); onMudou() }, [carregar, onMudou])
  const abrir = (c: any) => setQuem(c)
  return <>
    <p className="muted">O RH cadastra o rosto com o colaborador presente: ele lê o termo, autoriza, e olha para a câmera deste computador ou tablet. Não é preciso ter usuário no ERP; o colaborador precisa estar cadastrado em Funcionários, com cargo e área.</p>
    <div className="filtros"><label>Buscar colaborador<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Nome ou matrícula" /></label></div>
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Cargo</th><th>Área</th><th>Usuário no ERP</th><th>Rosto</th><th></th></tr></thead><tbody>
      {lista.map(c => <tr key={c.id}><td>{c.nome} <span className="muted">({c.matricula})</span></td><td>{c.cargo ?? '—'}</td><td>{c.departamento ?? '—'}</td>
        <td>{c.tem_usuario ? 'Sim' : <span className="muted">Não</span>}</td>
        <td>{c.tem_rosto ? <span className="status APROVADO">Cadastrado em {dataBR(c.rosto_em)}</span> : <span className="muted">Sem rosto</span>}</td>
        <td className="acoes">{!c.tem_rosto && <button className="pequeno" onClick={() => abrir(c)}>Cadastrar rosto</button>}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum colaborador ativo encontrado nas suas filiais.</div>}</div>

    <h2>Histórico de cadastros</h2>
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Situação</th><th>Cadastrado em</th><th>Observação</th><th></th></tr></thead><tbody>
      {bios.map(b => <tr key={b.id}><td>{b.funcionario} <span className="muted">({b.matricula})</span></td>
        <td><span className={`status ${b.estado === 'ATIVA' ? 'APROVADO' : 'CANCELADO'}`}>{b.estado === 'ATIVA' ? 'Ativo' : 'Excluído'}</span></td>
        <td>{dataBR(b.cadastrada_em)}</td>
        <td>{b.motivo_revogacao ?? ''}{b.recadastro_liberado ? ' · novo cadastro liberado' : ''}</td>
        <td className="acoes">{b.estado === 'ATIVA'
          ? <button className="pequeno" onClick={() => onRevogar(b, false)}>Excluir biometria</button>
          : !b.recadastro_liberado && <button className="pequeno" onClick={() => onRevogar(b, true)}>Liberar novo cadastro</button>}</td></tr>)}
    </tbody></table>{!bios.length && <div className="vazio">Nenhum rosto cadastrado ainda.</div>}</div>

    {quem && <CadastroRostoModal quem={quem} onFechar={() => setQuem(null)} onCadastrado={cadastrado} />}
  </>
}

/** claude-2 — cadastro do rosto pelo RH com o colaborador presente: aba Cadastros do ponto e logo depois da admissão. */
export function CadastroRostoModal({ quem, onFechar, onCadastrado }: { quem: any; onFechar: () => void; onCadastrado?: () => void }) {
  const [termo, setTermo] = useState('')
  const [aceite, setAceite] = useState(false)
  const [lendo, setLendo] = useState(false)
  const [resposta, setResposta] = useState<any>(null)
  useEffect(() => { api(`${F}/termo`).then((t: any) => setTermo(t.termo)).catch(() => undefined); carregarDetector().catch(() => undefined) }, [])
  const fim = useCallback((r: any, e?: string) => {
    setLendo(false); setResposta(r ?? { resultado: 'ERRO', mensagem: e || 'Não foi possível ler o rosto' })
    if (r?.resultado === 'CADASTRADA') onCadastrado?.()
  }, [onCadastrado])
  const ok = resposta?.resultado === 'CADASTRADA'
  const setQuem = (_: null) => onFechar()
  return <>
    {<Modal titulo={`Cadastrar rosto — ${quem.nome}${quem.cargo ? ` (${quem.cargo})` : ''}`} onFechar={onFechar}>
      {lendo ? <div className="facial-cartao"><Captura finalidade="CADASTRO" aceite rh={quem.id} onFim={fim} />
        <div className="botoes"><button onClick={() => setLendo(false)}>Cancelar</button></div></div>
      : resposta ? <>
        <div className={ok ? 'ok' : 'erro'}><b>{RESULTADO[resposta.resultado]?.[0] ?? 'Não foi possível'}.</b> {resposta.mensagem}</div>
        <div className="botoes">{!ok && <button onClick={() => { setResposta(null); setLendo(true) }}>Tentar de novo</button>}
          <button className="primario" onClick={() => setQuem(null)}>{ok ? 'Concluir' : 'Fechar'}</button></div>
      </> : <>
        <p className="muted">{quem.matricula} · {quem.departamento ?? 'sem área'}{quem.tem_usuario ? '' : ' · sem usuário no ERP (bate ponto só no tablet)'}</p>
        <p className="facial-termo">{termo || 'Carregando o termo…'}</p>
        <label className="facial-aceite"><input type="checkbox" checked={aceite} onChange={e => setAceite(e.target.checked)} /> {quem.nome} leu e autorizou o uso da biometria facial para o ponto (presencial)</label>
        <p className="muted">Peça para o colaborador ficar num lugar iluminado, sem boné nem óculos escuros, olhar para a câmera e virar o rosto para o lado indicado.</p>
        <div className="botoes"><button onClick={() => setQuem(null)}>Voltar</button>
          <button className="primario" disabled={!aceite} onClick={() => { setResposta(null); setLendo(true) }}>Abrir a câmera</button></div>
      </>}
    </Modal>}
  </>
}

// ---- RH: tablets da empresa -----------------------------------------------------------------------------------------
function Tablets({ setErro }: { setErro: (e: string) => void }) {
  const [lista, setLista] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  const [form, setForm] = useState<any>(null)
  const [novo, setNovo] = useState<any>(null)
  const [excluir, setExcluir] = useState<any>(null)  // claude-2 — tablet a excluir (confirmação na própria tela)
  const carregar = useCallback(() => { api(`${F}/totens`).then(setLista).catch(e => setErro(e.message)) }, [setErro])
  useEffect(() => { carregar(); api('/filiais').then(setFiliais).catch(() => undefined) }, [carregar])
  const criar = async () => {
    try { setNovo(await api(`${F}/totens`, { body: { nome: form.nome, filial_id: Number(form.filial_id) } })); setForm(null); carregar() } catch (e: any) { setErro(e.message) }
  }
  const nomeFilial = (id: number) => { const f = filiais.find((x: any) => x.id === id); return f ? (f.nome_fantasia || f.razao_social || f.nome) : id }
  const endereco = novo ? `${window.location.origin}/totem` : ''
  // claude-2 — pedidos feitos pelo próprio tablet: o RH confere o número na tela dele e aprova (sem digitar código)
  const [pedidos, setPedidos] = useState<any[]>([])
  const [decisao, setDecisao] = useState<Record<number, any>>({})
  const lerPedidos = useCallback(() => { api<any[]>(`${F}/totens/pedidos`).then(setPedidos).catch(() => undefined) }, [])
  useEffect(() => { lerPedidos(); const t = setInterval(lerPedidos, 8000); return () => clearInterval(t) }, [lerPedidos])
  const decidir = async (p: any, aprovar: boolean) => {
    const d = decisao[p.id] ?? {}
    try {
      await api(`${F}/totens/pedidos/${p.id}/decidir`, { body: { aprovar, numero: (d.numero ?? '').trim(), nome: d.nome ?? '', filial_id: Number(d.filial_id ?? filiais[0]?.id) } })
      setDecisao(x => ({ ...x, [p.id]: undefined })); lerPedidos(); carregar(); setErro('')
    } catch (e: any) { setErro(e.message) }
  }
  const aparelho = (ua: string | null) => !ua ? '—' : /Android/i.test(ua) ? 'Android' : /iPad|iPhone/i.test(ua) ? 'iPad/iPhone' : /Windows/i.test(ua) ? 'Windows' : /Mac OS/i.test(ua) ? 'Mac' : 'Navegador'
  return <>
    {pedidos.length > 0 && <div className="card fp-pedidos">
      <h3>Tablets pedindo autorização ({pedidos.length})</h3>
      <p className="muted">Confira se o número abaixo é o mesmo que aparece na tela do tablet e digite-o para aprovar. Pedido vale 15 minutos.</p>
      {pedidos.map(p => { const d = decisao[p.id] ?? {}; const set = (k: string, v: any) => setDecisao(x => ({ ...x, [p.id]: { ...(x[p.id] ?? {}), [k]: v } }))
        return <div key={p.id} className="fp-pedido">
          <div><span className="fp-numero">{p.numero}</span><span className="muted"> {aparelho(p.aparelho)} · pedido às {hora(p.criado_em)}</span></div>
          <div className="form">
            <label>Número na tela do tablet<input inputMode="numeric" maxLength={6} value={d.numero ?? ''} onChange={e => set('numero', e.target.value.replace(/\D/g, ''))} placeholder="6 dígitos" /></label>
            <label>Nome do tablet<input value={d.nome ?? ''} onChange={e => set('nome', e.target.value)} placeholder="Ex.: Recepção da loja" /></label>
            <label>Filial<select value={d.filial_id ?? filiais[0]?.id ?? ''} onChange={e => set('filial_id', e.target.value)}>
              {filiais.map((f: any) => <option key={f.id} value={f.id}>{f.nome_fantasia || f.razao_social || f.nome}</option>)}</select></label>
          </div>
          <div className="botoes"><button className="perigo" onClick={() => decidir(p, false)} disabled={(d.numero ?? '').length !== 6}>Recusar</button>
            <button className="primario" onClick={() => decidir(p, true)} disabled={(d.numero ?? '').length !== 6 || (d.nome ?? '').trim().length < 2}>Aprovar</button></div>
        </div> })}
    </div>}
    <p className="muted">O tablet fica na empresa: o colaborador toca em “Bater ponto”, olha para a câmera e o sistema reconhece quem é. Cada tablet recebe um código, mostrado uma única vez.</p>
    <p><a href="/ponto-app.html" target="_blank" rel="noopener">Baixar e instalar o app IJP Ponto</a> <span className="muted">— Android (APK), iPhone/iPad e computador</span></p>
    <div className="botoes" style={{ justifyContent: 'flex-start' }}><button onClick={() => setForm({ nome: '', filial_id: filiais[0]?.id ?? '' })}>Autorizar tablet</button></div>
    <div className="tabela"><table><thead><tr><th>Tablet</th><th>Filial</th><th>Situação</th><th>Último uso</th><th></th></tr></thead><tbody>
      {lista.map(t => <tr key={t.id}><td>{t.nome}</td><td>{nomeFilial(t.filial_id)}</td>
        <td><span className={`status ${t.ativo ? 'APROVADO' : 'CANCELADO'}`}>{t.ativo ? 'Ativo' : 'Desativado'}</span>
          {t.ativo && t.registrador === false && <> <a className="status CANCELADO" href="/folha/ponto-rep" title="Sem relógio de ponto (REP) na filial: o tablet reconhece, mas não registra a batida">Sem relógio de ponto</a></>}{/* claude-2 */}</td>
        <td>{t.ultimo_uso_em ? `${dataBR(t.ultimo_uso_em)} ${hora(t.ultimo_uso_em)}` : '—'}</td>
        <td className="acoes">{t.ativo && <button className="pequeno perigo" onClick={async () => {
          try { await api(`${F}/totens/${t.id}/desativar`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
        }}>Desativar</button>}
          <button className="pequeno perigo" onClick={() => setExcluir(t)}>Excluir</button>{/* claude-2 — excluir tablet */}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum tablet autorizado ainda.</div>}</div>
    {excluir && <Modal titulo={`Excluir o tablet ${excluir.nome}`} onFechar={() => setExcluir(null)} estreito>{/* claude-2 */}
      <p>O tablet sai da lista e deixa de bater ponto na hora. Para usar o aparelho de novo, é preciso autorizá-lo outra vez.</p>
      <p className="muted">As batidas e tentativas já feitas nele continuam no histórico do ponto.</p>
      <div className="botoes"><button onClick={() => setExcluir(null)}>Voltar</button>
        <button className="perigo" onClick={async () => {
          try { await api(`${F}/totens/${excluir.id}`, { method: 'DELETE' }); setExcluir(null); carregar(); setErro('') } catch (e: any) { setErro(e.message); setExcluir(null) }
        }}>Excluir tablet</button></div>
    </Modal>}
    {form && <Modal titulo="Autorizar tablet" onFechar={() => setForm(null)} estreito>
      <div className="form">
        <label>Nome do tablet<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} placeholder="Ex.: Recepção da loja" /></label>
        <label>Filial<select value={form.filial_id} onChange={e => setForm({ ...form, filial_id: e.target.value })}>
          {filiais.map((f: any) => <option key={f.id} value={f.id}>{f.nome_fantasia || f.razao_social || f.nome}</option>)}</select></label>
      </div>
      <div className="botoes"><button onClick={() => setForm(null)}>Voltar</button>
        <button className="primario" disabled={form.nome.trim().length < 2 || !form.filial_id} onClick={criar}>Autorizar</button></div>
    </Modal>}
    {novo && <Modal titulo={`Tablet “${novo.nome}” autorizado`} onFechar={() => setNovo(null)} estreito>
      <p>No tablet, instale o app IJP Ponto (<b>{window.location.origin}/ponto-app.html</b>) ou abra <b>{endereco}</b>, e cole o código abaixo. <b>Copie agora:</b> ele não aparece de novo.</p>
      <p className="fp-codigo">{novo.codigo}</p>
      <div className="botoes"><button onClick={async () => { try { await navigator.clipboard.writeText(novo.codigo) } catch { /* copiar à mão */ } }}>Copiar código</button>
        <button className="primario" onClick={() => setNovo(null)}>Pronto</button></div>
    </Modal>}
  </>
}

// ---- Tablet da empresa (página pública /totem): toque, rosto, nome e horários -------------------------------------------
const CHAVE_TABLET = 'erp_tablet_ponto'
const CHAVE_PEDIDO = 'erp_tablet_pedido'  // claude-2 — pedido de autorização em andamento
const lerTablet = () => { try { return localStorage.getItem(CHAVE_TABLET) || '' } catch { return '' } }

export function TotemPonto() {
  const [codigo, setCodigo] = useState(() => (noApp() && !lerServidor() ? '' : lerTablet()))
  const [digitado, setDigitado] = useState('')
  const [servidor, setServidor] = useState(() => lerServidor() || SERVIDOR_PADRAO)
  const [info, setInfo] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [lendo, setLendo] = useState(false)
  const [res, setRes] = useState<any>(null)
  const [agora, setAgora] = useState(new Date())
  // claude-2 — pedido de autorização: o código secreto nasce aqui; o servidor só recebe o hash e devolve um número
  const [pedido, setPedido] = useState<any>(() => { try { return JSON.parse(localStorage.getItem(CHAVE_PEDIDO) || 'null') } catch { return null } })
  const [pedindo, setPedindo] = useState(false)
  const gravarPedido = (p: any) => { setPedido(p); try { if (p) localStorage.setItem(CHAVE_PEDIDO, JSON.stringify(p)); else localStorage.removeItem(CHAVE_PEDIDO) } catch { /* sem armazenamento */ } }
  const pedirAutorizacao = async () => {
    setPedindo(true); setErro('')
    try {
      if (!crypto?.subtle) throw new Error('Abra o sistema pelo endereço seguro (https) para pedir a autorização')
      if (noApp()) try { localStorage.setItem(CHAVE_SERVIDOR, servidor.trim().replace(/\/+$/, '')) } catch { /* segue */ }
      const bytes = crypto.getRandomValues(new Uint8Array(24))
      const segredo = 'tablet-' + btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
      const h = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(segredo)))).map(b => b.toString(16).padStart(2, '0')).join('')
      const r = await doTablet('', '/totem/pedido', { token_hash: h }, 'POST')
      gravarPedido({ numero: r.numero, segredo, hash: h })
    } catch (e: any) { setErro(e.message) } finally { setPedindo(false) }
  }
  useEffect(() => {
    if (codigo || !pedido) return
    const ver = async () => {
      try {
        const s = await doTablet('', `/totem/pedido/${pedido.numero}?h=${pedido.hash}`, undefined, 'GET')
        if (s.status === 'APROVADO') {
          try { localStorage.setItem(CHAVE_TABLET, pedido.segredo) } catch { /* vale só nesta aba */ }
          gravarPedido(null); setCodigo(pedido.segredo)
        } else if (s.status === 'RECUSADO') { gravarPedido(null); setErro('O RH recusou o pedido deste tablet.') }
        else if (s.status === 'EXPIRADO') { gravarPedido(null); setErro('O pedido expirou (15 minutos). Peça de novo.') }
      } catch (e: any) { if (e.status === 404) { gravarPedido(null); setErro('Pedido não encontrado. Peça de novo.') } }
    }
    ver()
    const t = setInterval(ver, 4000)
    return () => clearInterval(t)
  }, [codigo, pedido])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const i = setInterval(() => setAgora(new Date()), 1000); return () => clearInterval(i) }, [])
  useEffect(() => { if (codigo) carregarDetector().catch(() => undefined) }, [codigo])  // pronto antes do 1º toque
  useEffect(() => {
    if (!codigo) return
    doTablet(codigo, '/totem/estado').then(d => { setInfo(d); setErro('') }).catch((e: any) => {
      if (e.status === 401) { try { localStorage.removeItem(CHAVE_TABLET) } catch { /* sem armazenamento */ } setCodigo('') }
      setErro(e.message)
    })
  }, [codigo])
  // depois de mostrar o resultado, volta sozinho para a tela inicial
  useEffect(() => { if (!res) return; const t = setTimeout(() => setRes(null), res.resultado === 'APROVADA' || res.resultado === 'JA_REGISTRADA' ? 9000 : 6000); return () => clearTimeout(t) }, [res])
  const fim = useCallback((r: any, e?: string) => { setLendo(false); setRes(r ?? { resultado: 'ERRO', mensagem: e || 'Não foi possível ler o rosto' }) }, [])

  if (!codigo && pedido) return <div className="totem"><div className="totem-caixa">
    <h1>Aguardando o RH</h1>
    <p>O RH recebeu um aviso. Mostre este número para quem vai aprovar:</p>
    <p className="totem-numero">{pedido.numero}</p>
    <p className="muted">Assim que o RH aprovar, este tablet libera sozinho. O pedido vale 15 minutos.</p>
    {erro && <div className="erro">{erro}</div>}
    <button className="totem-cancelar" onClick={() => { gravarPedido(null); setErro('') }}>Cancelar pedido</button>
  </div></div>

  if (!codigo) return <div className="totem"><div className="totem-caixa">
    <img src="/marca/logo-ijp-olive.png" alt="Grupo IJP" className="totem-logo" onError={e => { (e.target as HTMLImageElement).style.display = 'none' }} />
    <h1>Ponto pelo rosto</h1>
    <p>Este tablet ainda não foi autorizado. Peça a autorização ao RH: ele recebe um aviso e aprova em RH › Ponto facial › Tablets.</p>
    {erro && <div className="erro">{erro}</div>}
    <button className="primario totem-botao" disabled={pedindo || (noApp() && !/^https?:\/\/\S+$/.test(servidor.trim()))} onClick={pedirAutorizacao}>{pedindo ? 'Enviando…' : 'Pedir autorização ao RH'}</button>
    <details className="totem-alternativa"><summary>Já tenho o código do tablet</summary>
    {noApp() && <label className="totem-rotulo">Endereço do sistema
      <input className="totem-campo" value={servidor} onChange={e => setServidor(e.target.value)} inputMode="url" autoCapitalize="none" placeholder="https://…" /></label>}
    <label className="totem-rotulo">Código do tablet
      <input className="totem-campo" value={digitado} onChange={e => setDigitado(e.target.value)} autoCapitalize="none" placeholder="tablet-…" /></label>
    <button className="primario totem-botao" disabled={digitado.trim().length < 10 || (noApp() && !/^https?:\/\/\S+$/.test(servidor.trim()))} onClick={() => {
      try {
        if (noApp()) localStorage.setItem(CHAVE_SERVIDOR, servidor.trim().replace(/\/+$/, ''))
        localStorage.setItem(CHAVE_TABLET, digitado.trim())
      } catch { /* sem armazenamento: vale só nesta aba */ }
      setCodigo(digitado.trim())
    }}>Autorizar este tablet</button>
    </details>
  </div></div>

  const ok = res && (res.resultado === 'APROVADA' || res.resultado === 'JA_REGISTRADA')
  return <div className="totem">
    <div className="totem-topo"><span>{info?.nome}{info?.filial ? ` · ${info.filial}` : ''}</span>
      <span className="totem-relogio">{agora.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}</span></div>
    {lendo ? <div className="totem-caixa"><Captura finalidade="MARCACAO" tablet={codigo} onFim={fim} />
      <button className="totem-cancelar" onClick={() => setLendo(false)}>Cancelar</button></div>
    : res ? <div className={`totem-caixa totem-resultado ${ok ? 'certo' : 'errado'}`} onClick={() => setRes(null)}>
      {res.nome && <h1>{res.nome}</h1>}
      {res.cargo && <p className="totem-cargo">{res.cargo}</p>}
      {ok ? <p className="totem-batida">{res.rotulo_batida}{res.hora ? <> às <b>{hora(res.hora)}</b></> : null}</p>
        : <p className="totem-batida">{RESULTADO[res.resultado]?.[0] ?? 'Não foi possível'}</p>}
      <p>{res.resultado === 'APROVADA' ? 'Ponto registrado.' : res.mensagem}</p>
      {res.aviso && <p className={`totem-aviso${res.alerta ? ' alerta' : ''}`}>{res.aviso}</p>}{/* claude-2 — vermelho: atraso ou jornada passada */}
      {res.batidas && <div className="totem-dia">{res.batidas.map((b: any) => <div key={b.tipo}><span>{b.rotulo}</span><b>{b.hora ? hora(b.hora) : '—'}</b></div>)}</div>}
    </div>
    : <div className="totem-caixa">
      <p className="totem-data">{agora.toLocaleDateString('pt-BR', { weekday: 'long', day: '2-digit', month: 'long' })}</p>
      <button className="primario totem-bater" disabled={!info?.ativo_piloto || info?.registrador === false} onClick={() => { setRes(null); setLendo(true) }}>Bater ponto</button>
      {info?.registrador === false && <div className="erro">{info.aviso_registrador}</div>}{/* claude-2 — sem REP na filial */}
      <p className="muted">Toque, olhe para a câmera e siga as setas. {info && !info.ativo_piloto && 'O piloto do ponto facial está desligado.'}</p>
      {erro && <div className="erro">{erro}</div>}
    </div>}
  </div>
}
