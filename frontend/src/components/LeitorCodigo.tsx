// claude-2 — V10 pacote A: campo de leitura de código (leitor USB / teclado-cunha, câmera do celular, digitação)
import { useEffect, useRef, useState } from 'react'

type Props = {
  /** recebe o código lido; devolva uma promessa para o campo esperar e limpar só depois do envio */
  aoLer: (codigo: string) => void | Promise<unknown>
  rotulo?: string
  placeholder?: string
}

const temCamera = () => typeof window !== 'undefined' && 'BarcodeDetector' in window && !!navigator.mediaDevices?.getUserMedia

/**
 * O leitor USB (teclado-cunha) "digita" o código e termina com Enter: o campo fica sempre com o foco e envia no Enter.
 * Onde o navegador tem BarcodeDetector (Chrome/Android) o botão "Câmera" lê o código pela câmera; nos demais
 * navegadores o botão não aparece e a digitação continua valendo.
 */
export default function LeitorCodigo({ aoLer, rotulo = 'Código lido', placeholder = 'Bipe ou digite e tecle Enter' }: Props) {
  const [texto, setTexto] = useState('')
  const [camera, setCamera] = useState(false)
  const [erro, setErro] = useState('')
  const entrada = useRef<HTMLInputElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const ocupado = useRef(false)

  const enviar = async (valor: string) => {
    const v = valor.trim()
    if (!v || ocupado.current) return
    ocupado.current = true
    try { await aoLer(v); setTexto('') } finally { ocupado.current = false; entrada.current?.focus() }
  }

  useEffect(() => {
    if (!camera) return
    let parar = false
    let fluxo: MediaStream | null = null
    let quadro = 0
    ;(async () => {
      try {
        const Detector = (window as any).BarcodeDetector
        const detector = new Detector()
        fluxo = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })
        if (parar) { fluxo.getTracks().forEach(t => t.stop()); return }
        const el = video.current
        if (!el) return
        el.srcObject = fluxo
        await el.play()
        const ler = async () => {
          if (parar) return
          try {
            const achados = await detector.detect(el)
            if (achados.length) {
              setCamera(false)
              await enviar(String(achados[0].rawValue))
              return
            }
          } catch { /* quadro sem código: tenta o próximo */ }
          quadro = window.setTimeout(ler, 250)
        }
        ler()
      } catch (e: any) {
        setErro(e?.message ?? 'Não foi possível abrir a câmera')
        setCamera(false)
      }
    })()
    return () => { parar = true; window.clearTimeout(quadro); fluxo?.getTracks().forEach(t => t.stop()) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [camera])

  return (
    <div className="leitor-codigo">
      <label>{rotulo}
        <input ref={entrada} autoFocus value={texto} placeholder={placeholder} autoComplete="off" inputMode="text"
          onChange={e => setTexto(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void enviar(texto) } }} />
      </label>
      <div className="botoes">
        <button type="button" className="primario" disabled={!texto.trim()} onClick={() => void enviar(texto)}>Registrar</button>
        {temCamera() && <button type="button" onClick={() => { setErro(''); setCamera(c => !c) }}>{camera ? 'Fechar câmera' : 'Câmera'}</button>}
      </div>
      {erro && <div className="erro">{erro}</div>}
      {camera && <video ref={video} className="leitor-video" muted playsInline />}
    </div>
  )
}
