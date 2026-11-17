// claude-2 — Ponto facial (piloto): cadastro do rosto, prova de vida por movimentos sorteados pelo servidor e marcação
// pelo canal do relógio (REP). O reconhecimento roda no navegador (face-api, modelos em /ponto-facial); o servidor
// confere o desafio, a coerência dos quadros e a distância até o rosto cadastrado.
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, dataBR, getColigada, getFilial, getToken, hoje } from '../api'
import Modal from '../components/Modal'

const F = '/folha/ponto-facial'
const hora = (s?: string | null) => (s ? s.slice(11, 16) : '')
const RESULTADO: Record<string, [string, string]> = {
  APROVADA: ['Ponto registrado', 'APROVADO'], CADASTRADA: ['Rosto cadastrado', 'APROVADO'],
  ROSTO_DIFERENTE: ['Rosto não confere', 'CANCELADO'], SEM_PROVA_DE_VIDA: ['Sem prova de vida', 'CANCELADO'],
  CAPTURA_INCONSISTENTE: ['Rostos diferentes na captura', 'CANCELADO'], REPETIDA: ['Reenvio recusado', 'CANCELADO'],
  DESAFIO_INVALIDO: ['Desafio inválido', 'CANCELADO'], BLOQUEADA: ['Bloqueado', 'CANCELADO'],
  NAO_RECONHECIDO: ['Rosto não reconhecido', 'CANCELADO'], AMBIGUO: ['Rostos parecidos: repetir', 'CANCELADO'],
  JA_REGISTRADA: ['Já registrada', 'ABERTO'], SEM_VINCULO: ['Sem usuário vinculado', 'CANCELADO'],
}
const Resultado = ({ r }: { r: string }) => {
  const [rotulo, cls] = RESULTADO[r] ?? [r, '']
  return <span className={`status ${cls}`}>{rotulo}</span>
}
const similaridade = (t: any) => (t.distancia == null ? '—'
  : `${t.distancia.toFixed(2).replace('.', ',')} (limite ${Number(t.limiar).toFixed(2).replace('.', ',')})`)

// ---- motor facial (carregado só nesta tela) ---------------------------------------------------------------------------
declare global { interface Window { faceapi?: any } }
let motor: Promise<any> | null = null
function carregarMotor(): Promise<any> {
  if (motor) return motor
  motor = new Promise<any>((ok, falha) => {
    if (window.faceapi) return ok(window.faceapi)
    const s = document.createElement('script')
    s.src = '/ponto-facial/face-api.js'
    s.onload = () => (window.faceapi ? ok(window.faceapi) : falha(new Error('Reconhecimento facial indisponível')))
    s.onerror = () => falha(new Error('Não foi possível carregar o reconhecimento facial'))
    document.head.appendChild(s)
  }).then(async (fa: any) => {
    const t0 = performance.now()
    // aceleração gráfica (WebGL); se o aparelho não responder em 15 s, segue no processador (mais lento, mas funciona)
    const gpu = await Promise.race([fa.tf.setBackend('webgl').catch(() => false), new Promise(r => setTimeout(() => r(false), 15_000))])
    if (!gpu) await fa.tf.setBackend('cpu')
    await fa.tf.ready()
    console.info(`[ponto facial] motor ${fa.tf.getBackend()} em ${Math.round(performance.now() - t0)} ms`)
    const base = '/ponto-facial/modelos'
    await Promise.all([fa.nets.ssdMobilenetv1.loadFromUri(base), fa.nets.faceLandmark68Net.loadFromUri(base),
      fa.nets.faceRecognitionNet.loadFromUri(base)])
    console.info(`[ponto facial] modelos carregados em ${Math.round(performance.now() - t0)} ms`)
    return fa
  })
  motor.catch(() => { motor = null })
  return motor
}

/** Giro do rosto: deslocamento do nariz em relação ao meio dos olhos, em distâncias entre os olhos.
 * Na imagem crua da câmera (sem espelhar), positivo = a pessoa virou para a ESQUERDA dela. */
function giroDoRosto(marcos: any): number {
  const p = marcos.positions
  const centro = (a: number, b: number) => {
    let x = 0, y = 0
    for (let i = a; i <= b; i++) { x += p[i].x; y += p[i].y }
    return { x: x / (b - a + 1), y: y / (b - a + 1) }
  }
  const e1 = centro(36, 41), e2 = centro(42, 47)
  const dist = Math.hypot(e2.x - e1.x, e2.y - e1.y) || 1
  return (p[30].x - (e1.x + e2.x) / 2) / dist
}

const INSTRUCAO: Record<string, string> = {
  FRENTE: 'Olhe de frente para a câmera', ESQUERDA: 'Vire o rosto devagar para a sua ESQUERDA ←',
  DIREITA: 'Vire o rosto devagar para a sua DIREITA →', VOLTA: 'Volte a olhar de frente', ENVIANDO: 'Conferindo…',
}
const FRONTAL = 0.12

type Resposta = { resultado: string; mensagem: string; distancia?: number; limiar?: number; ponto?: any; [k: string]: any }

/** Chamada do tablet da empresa: só o código do tablet (sem login de pessoa). */
async function doTablet(codigo: string, caminho: string, corpo?: unknown) {
  const res = await fetch(`/api${F}${caminho}`, { method: corpo === undefined && caminho.endsWith('estado') ? 'GET' : 'POST',
    headers: { 'X-Totem-Token': codigo, ...(corpo !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: corpo !== undefined ? JSON.stringify(corpo) : undefined })
  const dados = await res.json().catch(() => ({}))
  if (!res.ok) throw Object.assign(new Error(typeof dados.detail === 'string' ? dados.detail : 'Falha ao falar com o servidor'), { status: res.status })
  return dados
}

function Captura({ finalidade, aceite, tipo, tablet, onFim }: { finalidade: 'CADASTRO' | 'MARCACAO'; aceite?: boolean; tipo?: string
  tablet?: string  // código do tablet da empresa: identifica quem é, sem login
  onFim: (r: Resposta | null, erro?: string) => void }) {
  const video = useRef<HTMLVideoElement>(null)
  const [fase, setFase] = useState('PREPARANDO')
  const [giro, setGiro] = useState(0)
  const [dica, setDica] = useState('Abrindo a câmera…')
  const [restante, setRestante] = useState(120)
  const [passo, setPasso] = useState(0)
  const [total, setTotal] = useState(0)

  useEffect(() => {
    const vivo = { current: true }  // por execução do efeito (o modo estrito do React roda o efeito duas vezes)
    let fluxo: MediaStream | null = null
    const espera = (ms: number) => new Promise(r => setTimeout(r, ms))
    const sair = (r: Resposta | null, erro?: string) => { if (vivo.current) { vivo.current = false; onFim(r, erro) } }
    ;(async () => {
      try {
        if (!window.isSecureContext) throw new Error('A câmera só abre em endereço seguro (https:// ou localhost). No celular, use o endereço https do ambiente de teste.')
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('Este navegador não dá acesso à câmera')
        // câmera e motor em paralelo, cada um com a sua mensagem e o seu limite de tempo (a tela nunca fica parada sem dizer o porquê)
        let camOk = false, motorOk = false
        const situacao = () => { if (vivo.current) setDica(!camOk
          ? 'Aguardando a câmera. Se o navegador perguntar, toque em PERMITIR (o aviso pode estar no ícone de câmera da barra de endereço).'
          : !motorOk ? 'Câmera aberta. Carregando o reconhecimento facial (na primeira vez pode levar até 1 minuto)…' : 'Preparando…') }
        const limite = <T,>(p: Promise<T>, ms: number, msg: string) =>
          Promise.race([p, new Promise<T>((_, falha) => setTimeout(() => falha(new Error(msg)), ms))])
        const cam = navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } }, audio: false })
          .then(async s => {
            if (!vivo.current) { s.getTracks().forEach(t => t.stop()); return }
            fluxo = s
            if (video.current) { video.current.srcObject = s; await video.current.play().catch(() => undefined) }
            camOk = true; situacao()
          })
        const mot = carregarMotor().then(fa => { motorOk = true; situacao(); return fa })
        situacao()
        const [fa] = await Promise.all([
          limite(mot, 120_000, 'O reconhecimento facial não terminou de carregar em 2 minutos. Recarregue a página (Ctrl+F5) e tente de novo; se repetir, use outro navegador (Chrome ou Edge).'),
          limite(cam, 60_000, 'A câmera não abriu. Confira se o navegador tem permissão para a câmera (ícone na barra de endereço) e se nenhum outro programa (Teams, Zoom, outra aba) está usando a câmera.')])
        if (!vivo.current) return
        // aquece o modelo antes de pedir o desafio: a 1ª detecção compila os shaders e pode levar alguns segundos
        setDica('Preparando o reconhecimento (só na primeira vez demora)…')
        const opcoes = new fa.SsdMobilenetv1Options({ minConfidence: 0.6 })
        await limite(fa.detectSingleFace(video.current!, opcoes).withFaceLandmarks().withFaceDescriptor(), 90_000,
          'O aparelho demorou demais para processar a imagem. Feche outras abas e tente de novo.')
        if (!vivo.current) return
        const d: any = tablet ? await doTablet(tablet, '/totem/desafio') : await api(`${F}/desafios`, { body: { finalidade } })
        const prazo = Date.now() + 110_000
        const etapas = ['FRENTE', ...d.acoes, 'VOLTA']
        setTotal(etapas.length)
        const descritores: number[][] = []
        const giros: number[][] = []  // o rosto virado também é conferido: tem de ser a mesma pessoa de frente
        const passos: { acao: string; giro: number }[] = []
        const inicio = finalidade === 'CADASTRO' ? 2 : 1
        let foto = ''
        let expirou = false
        const instantaneo = () => {
          const v = video.current!, c = document.createElement('canvas')
          c.width = 240; c.height = Math.round(240 * v.videoHeight / v.videoWidth)
          c.getContext('2d')!.drawImage(v, 0, 0, c.width, c.height)
          return c.toDataURL('image/jpeg', 0.7)
        }
        etapas: for (let e = 0; e < etapas.length; e++) {
          const etapa = etapas[e]
          setFase(etapa); setPasso(e); setDica(INSTRUCAO[etapa])
          let seguidos = 0, pico = 0
          const alvo = etapa === 'FRENTE' ? inicio : etapa === 'VOLTA' ? d.amostras - inicio : 0
          let capturados = 0
          for (;;) {
            if (!vivo.current) return
            if (Date.now() > prazo) {
              if (finalidade === 'CADASTRO') throw new Error('O tempo acabou (2 minutos). Comece de novo.')
              expirou = true; foto = foto || instantaneo(); break etapas  // a tentativa fica registrada para o RH
            }
            setRestante(Math.max(0, Math.round((prazo - Date.now()) / 1000)))
            const v = video.current!
            const frontal = etapa === 'FRENTE' || etapa === 'VOLTA'
            const det = await fa.detectSingleFace(v, opcoes).withFaceLandmarks().withFaceDescriptor()
            if (!det) {
              setDica(frontal ? 'Não encontrei o rosto. Fique de frente, com luz no rosto.' : 'Não estou vendo o rosto: vire um pouco menos.')
              seguidos = 0; await espera(60); continue
            }
            if (det.detection.box.width < v.videoWidth * 0.18) { setDica('Aproxime o rosto da câmera'); seguidos = 0; await espera(60); continue }
            const g = giroDoRosto(det.landmarks)
            setGiro(g)
            if (frontal) {
              if (Math.abs(g) < FRONTAL) {
                seguidos++
                setDica(INSTRUCAO[etapa])
                if (seguidos >= 2) {
                  descritores.push(Array.from(det.descriptor as Float32Array))
                  capturados++
                  if (etapa === 'VOLTA' && !foto) foto = instantaneo()
                  if (capturados >= alvo) break
                  await espera(150)
                }
              } else { seguidos = 0; setDica(INSTRUCAO[etapa]) }
            } else {
              const certo = etapa === 'ESQUERDA' ? g >= d.giro_minimo : g <= -d.giro_minimo
              if (Math.abs(g) > Math.abs(pico) && (etapa === 'ESQUERDA' ? g > 0 : g < 0)) pico = g
              seguidos = certo ? seguidos + 1 : 0
              if (seguidos >= 2) {
                passos.push({ acao: etapa, giro: Number(pico.toFixed(3)) })
                giros.push(Array.from(det.descriptor as Float32Array))
                break
              }
            }
            await espera(40)
          }
        }
        setFase('ENVIANDO'); setDica(expirou ? 'O tempo acabou. Registrando a tentativa…' : INSTRUCAO.ENVIANDO)
        const corpo: any = { nonce: d.nonce, descritores, descritores_giro: giros, passos, foto }
        if (finalidade === 'CADASTRO') corpo.aceite_termo = !!aceite
        if (finalidade === 'MARCACAO' && tipo) corpo.tipo_batida = tipo
        const r: Resposta = tablet ? await doTablet(tablet, '/totem/marcar', corpo)
          : await api(`${F}/${finalidade === 'CADASTRO' ? 'cadastro' : 'marcar'}`, { body: corpo })
        sair(r)
      } catch (e: any) {
        const msg = e?.name === 'NotAllowedError' ? 'Permissão da câmera negada. Libere a câmera para este site e tente de novo.' : e?.message
        sair(null, msg || 'Falha na captura')
      }
    })()
    return () => { vivo.current = false; fluxo?.getTracks().forEach(t => t.stop()) }
  }, [finalidade, aceite, tipo, tablet, onFim])

  const seta = fase === 'ESQUERDA' ? 'facial-guia esquerda' : fase === 'DIREITA' ? 'facial-guia direita' : 'facial-guia'
  return <div className="facial-captura">
    <div className="facial-video">
      <video ref={video} playsInline muted />
      <div className={seta} />
    </div>
    <p className="facial-instrucao">{dica}</p>
    {total > 0 && <div className="facial-passos">{Array.from({ length: total }, (_, i) =>
      <span key={i} className={i < passo ? 'feito' : i === passo ? 'atual' : ''} />)}</div>}
    <p className="muted facial-medida">Tempo: {restante}s · giro medido: {giro.toFixed(2)}</p>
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
  useEffect(() => { carregar() }, [carregar])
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
  const topo = <div className="topo"><h1>Ponto da minha área</h1><span className="status ABERTO">Piloto</span></div>
  if (!a) return <>{topo}{erro && <div className="erro">{erro}</div>}</>
  if (!a.gestor) return <>{topo}<div className="vazio">Você não é responsável por nenhuma área. O RH define o responsável de cada departamento.</div></>
  const pendentes = pedidos.filter(p => p.estado === 'COM_GESTOR')
  return <>
    {topo}
    <p className="muted">{a.departamentos.map((d: any) => d.descricao).join(', ')}</p>
    {erro && <div className="erro">{erro}</div>}
    <h2>Reajustes para aprovar {pendentes.length > 0 && <span className="status ABERTO">{pendentes.length}</span>}</h2>
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Batida</th><th>Dia e hora pedidos</th><th>Motivo</th><th></th></tr></thead><tbody>
      {pendentes.map(p => <tr key={p.id}><td>{p.funcionario}</td><td>{BATIDA[p.tipo_batida] ?? p.tipo}</td>
        <td>{dataBR(p.data)} {hora(p.hora_marcacao)}</td><td>{p.motivo}</td>
        <td className="acoes"><button className="pequeno" onClick={() => setDecidir(p)}>Decidir</button></td></tr>)}
    </tbody></table>{!pendentes.length && <div className="vazio">Nenhum reajuste aguardando você.</div>}</div>

    <h2>Equipe hoje</h2>
    <GradeDias dias={a.equipe.map((e: any) => ({ data: String(e.funcionario_id), rotulo: e.nome, batidas: e.batidas }))} />

    <h2>Tempo de almoço da área</h2>
    <RegrasAlmoco regras={regras} rh={false} departamentos={a.departamentos} onMudou={carregar} setErro={setErro} />

    <h2>Indicadores do mês</h2>
    <Indicadores linhas={a.indicadores} />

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
  const [aba, setAba] = useState<'indicadores' | 'almoco' | 'cadastros' | 'tentativas' | 'tablets'>('indicadores')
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
      {([['indicadores', 'Indicadores por área'], ['almoco', `Tempo de almoço${pendRegras ? ` (${pendRegras})` : ''}`], ['cadastros', 'Cadastros'], ['tentativas', 'Tentativas'], ['tablets', 'Tablets']] as const)
        .map(([k, r]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}
    </div>
    {aba === 'indicadores' && <>
      <div className="filtros"><label>De<input type="date" value={periodo.de} onChange={e => setPeriodo({ ...periodo, de: e.target.value })} /></label>
        <label>Até<input type="date" value={periodo.ate} onChange={e => setPeriodo({ ...periodo, ate: e.target.value })} /></label></div>
      <Indicadores linhas={ind} />
      <p className="muted">Taxa de esquecimento = pedidos de reajuste ÷ (batidas pelo rosto + pedidos). Almoço curto = volta antes do tempo da regra.</p>
    </>}
    {aba === 'tablets' && <Tablets setErro={setErro} />}
    {aba === 'almoco' && <RegrasAlmoco regras={regras} rh departamentos={[]} onMudou={carregar} setErro={setErro} />}
    {aba === 'cadastros' && <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Situação</th><th>Cadastrado em</th><th>Observação</th><th></th></tr></thead><tbody>
      {bios.map(b => <tr key={b.id}><td>{b.funcionario} <span className="muted">({b.matricula})</span></td>
        <td><span className={`status ${b.estado === 'ATIVA' ? 'APROVADO' : 'CANCELADO'}`}>{b.estado === 'ATIVA' ? 'Ativo' : 'Excluído'}</span></td>
        <td>{dataBR(b.cadastrada_em)}</td>
        <td>{b.motivo_revogacao ?? ''}{b.recadastro_liberado ? ' · novo cadastro liberado' : ''}</td>
        <td className="acoes">{b.estado === 'ATIVA'
          ? <button className="pequeno" onClick={() => { setRevogar(b); setLiberar(false) }}>Excluir biometria</button>
          : !b.recadastro_liberado && <button className="pequeno" onClick={() => { setRevogar(b); setLiberar(true) }}>Liberar novo cadastro</button>}</td></tr>)}
    </tbody></table>{!bios.length && <div className="vazio">Nenhum rosto cadastrado ainda.</div>}</div>}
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

// ---- RH: tablets da empresa -----------------------------------------------------------------------------------------
function Tablets({ setErro }: { setErro: (e: string) => void }) {
  const [lista, setLista] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  const [form, setForm] = useState<any>(null)
  const [novo, setNovo] = useState<any>(null)
  const carregar = useCallback(() => { api(`${F}/totens`).then(setLista).catch(e => setErro(e.message)) }, [setErro])
  useEffect(() => { carregar(); api('/filiais').then(setFiliais).catch(() => undefined) }, [carregar])
  const criar = async () => {
    try { setNovo(await api(`${F}/totens`, { body: { nome: form.nome, filial_id: Number(form.filial_id) } })); setForm(null); carregar() } catch (e: any) { setErro(e.message) }
  }
  const nomeFilial = (id: number) => { const f = filiais.find((x: any) => x.id === id); return f ? (f.nome_fantasia || f.razao_social || f.nome) : id }
  const endereco = novo ? `${window.location.origin}/totem` : ''
  return <>
    <p className="muted">O tablet fica na empresa: o colaborador toca em “Bater ponto”, olha para a câmera e o sistema reconhece quem é. Cada tablet recebe um código, mostrado uma única vez.</p>
    <div className="botoes" style={{ justifyContent: 'flex-start' }}><button onClick={() => setForm({ nome: '', filial_id: filiais[0]?.id ?? '' })}>Autorizar tablet</button></div>
    <div className="tabela"><table><thead><tr><th>Tablet</th><th>Filial</th><th>Situação</th><th>Último uso</th><th></th></tr></thead><tbody>
      {lista.map(t => <tr key={t.id}><td>{t.nome}</td><td>{nomeFilial(t.filial_id)}</td>
        <td><span className={`status ${t.ativo ? 'APROVADO' : 'CANCELADO'}`}>{t.ativo ? 'Ativo' : 'Desativado'}</span></td>
        <td>{t.ultimo_uso_em ? `${dataBR(t.ultimo_uso_em)} ${hora(t.ultimo_uso_em)}` : '—'}</td>
        <td className="acoes">{t.ativo && <button className="pequeno perigo" onClick={async () => {
          try { await api(`${F}/totens/${t.id}/desativar`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
        }}>Desativar</button>}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum tablet autorizado ainda.</div>}</div>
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
      <p>No tablet, abra <b>{endereco}</b> e cole o código abaixo. <b>Copie agora:</b> ele não aparece de novo.</p>
      <p className="fp-codigo">{novo.codigo}</p>
      <div className="botoes"><button onClick={async () => { try { await navigator.clipboard.writeText(novo.codigo) } catch { /* copiar à mão */ } }}>Copiar código</button>
        <button className="primario" onClick={() => setNovo(null)}>Pronto</button></div>
    </Modal>}
  </>
}

// ---- Tablet da empresa (página pública /totem): toque, rosto, nome e horários -------------------------------------------
const CHAVE_TABLET = 'erp_tablet_ponto'
const lerTablet = () => { try { return localStorage.getItem(CHAVE_TABLET) || '' } catch { return '' } }

export function TotemPonto() {
  const [codigo, setCodigo] = useState(lerTablet)
  const [digitado, setDigitado] = useState('')
  const [info, setInfo] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [lendo, setLendo] = useState(false)
  const [res, setRes] = useState<any>(null)
  const [agora, setAgora] = useState(new Date())
  useEffect(() => { const i = setInterval(() => setAgora(new Date()), 1000); return () => clearInterval(i) }, [])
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

  if (!codigo) return <div className="totem"><div className="totem-caixa">
    <img src="/marca/logo-ijp-olive.png" alt="Grupo IJP" className="totem-logo" onError={e => { (e.target as HTMLImageElement).style.display = 'none' }} />
    <h1>Ponto pelo rosto</h1>
    <p>Este tablet ainda não foi autorizado. Peça ao RH o código do tablet (RH › Ponto facial › Tablets) e cole abaixo.</p>
    {erro && <div className="erro">{erro}</div>}
    <input className="totem-campo" value={digitado} onChange={e => setDigitado(e.target.value)} placeholder="tablet-…" />
    <button className="primario totem-botao" disabled={digitado.trim().length < 10} onClick={() => {
      try { localStorage.setItem(CHAVE_TABLET, digitado.trim()) } catch { /* sem armazenamento: vale só nesta aba */ }
      setCodigo(digitado.trim())
    }}>Autorizar este tablet</button>
  </div></div>

  const ok = res && (res.resultado === 'APROVADA' || res.resultado === 'JA_REGISTRADA')
  return <div className="totem">
    <div className="totem-topo"><span>{info?.nome}{info?.filial ? ` · ${info.filial}` : ''}</span>
      <span className="totem-relogio">{agora.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}</span></div>
    {lendo ? <div className="totem-caixa"><Captura finalidade="MARCACAO" tablet={codigo} onFim={fim} />
      <button className="totem-cancelar" onClick={() => setLendo(false)}>Cancelar</button></div>
    : res ? <div className={`totem-caixa totem-resultado ${ok ? 'certo' : 'errado'}`} onClick={() => setRes(null)}>
      {res.nome && <h1>{res.nome}</h1>}
      {ok ? <p className="totem-batida">{res.rotulo_batida}{res.hora ? <> às <b>{hora(res.hora)}</b></> : null}</p>
        : <p className="totem-batida">{RESULTADO[res.resultado]?.[0] ?? 'Não foi possível'}</p>}
      <p>{res.resultado === 'APROVADA' ? 'Ponto registrado.' : res.mensagem}</p>
      {res.aviso && <p className="totem-aviso">{res.aviso}</p>}
      {res.batidas && <div className="totem-dia">{res.batidas.map((b: any) => <div key={b.tipo}><span>{b.rotulo}</span><b>{b.hora ? hora(b.hora) : '—'}</b></div>)}</div>}
    </div>
    : <div className="totem-caixa">
      <p className="totem-data">{agora.toLocaleDateString('pt-BR', { weekday: 'long', day: '2-digit', month: 'long' })}</p>
      <button className="primario totem-bater" disabled={!info?.ativo_piloto} onClick={() => { setRes(null); setLendo(true) }}>Bater ponto</button>
      <p className="muted">Toque, olhe para a câmera e siga as setas. {info && !info.ativo_piloto && 'O piloto do ponto facial está desligado.'}</p>
      {erro && <div className="erro">{erro}</div>}
    </div>}
  </div>
}
