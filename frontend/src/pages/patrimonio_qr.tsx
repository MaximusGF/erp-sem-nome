// Leitura de etiqueta QR no inventário patrimonial (V10-SUP-04, claude-2 — pacote A2)
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'

const SIT: Record<string, string> = { LOCALIZADO: 'Encontrado no local', LOCAL_DIVERGENTE: 'Divergência de local', NAO_CADASTRADO: 'Sem cadastro', AVARIADO: 'Avariado' }

export function LeituraQR() {
  const [inventarios, setInventarios] = useState<any[]>([])
  const [inv, setInv] = useState('')
  const [local, setLocal] = useState('')
  const [texto, setTexto] = useState('')
  const [lidos, setLidos] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [camera, setCamera] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  useEffect(() => { api<any[]>('/patrimonio/inventarios?status=EM_CONTAGEM').then(l => { setInventarios(l); if (l[0]) setInv(String(l[0].id)) }).catch(e => setErro(e.message)) }, [])
  const enviar = async (qr: string) => {
    try {
      setErro('')
      const r = await api<any>(`/patrimonio/inventarios/${inv}/leituras`, { method: 'POST', body: { leituras: [{ qr, local_fisico: local }] } })
      setLidos(l => [...r.lidos, ...l]); setTexto('')
    } catch (e: any) { setErro(e.message) }
  }
  useEffect(() => {  // câmera do celular quando o navegador sabe ler QR; senão digita ou usa leitor USB
    const BD = (window as any).BarcodeDetector
    if (!camera || !BD) return
    let parar = false
    let fluxo: MediaStream | null = null
    const det = new BD({ formats: ['qr_code'] })
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } }).then(async s => {
      fluxo = s
      if (video.current) { video.current.srcObject = s; await video.current.play() }
      let ultimo = ''
      while (!parar && video.current) {
        const c = await det.detect(video.current).catch(() => [])
        if (c[0] && c[0].rawValue !== ultimo) { ultimo = c[0].rawValue; await enviar(ultimo) }
        await new Promise(r => setTimeout(r, 400))
      }
    }).catch(e => setErro(e.message))
    return () => { parar = true; fluxo?.getTracks().forEach(t => t.stop()) }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [camera, inv, local])
  const pronto = !!inv && local.trim().length > 0
  return (
    <>
      <div className="topo"><h1>Leitura de etiqueta (QR)</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label>Inventário em contagem<select value={inv} onChange={e => setInv(e.target.value)}>{inventarios.map(i => <option key={i.id} value={i.id}>{i.campanha}</option>)}</select></label>
        <label>Local onde você está<input value={local} onChange={e => setLocal(e.target.value)} placeholder="Ex.: Sala 1" /></label>
        <label className="span2">Etiqueta (leitor ou digitação)<input value={texto} disabled={!pronto} onChange={e => setTexto(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && texto) enviar(texto) }} placeholder="PAT:1234" /></label></div>
      <div className="botoes"><button disabled={!pronto || !(window as any).BarcodeDetector} onClick={() => setCamera(c => !c)}>{camera ? 'Parar câmera' : 'Ler com a câmera'}</button></div>
      {camera && <video ref={video} playsInline muted style={{ width: '100%', maxWidth: 420 }} />}
      <div className="tabela"><table><thead><tr><th>Bem</th><th>Resultado</th><th>Observação</th></tr></thead>
        <tbody>{lidos.map((l, i) => <tr key={i}><td>{l.tombo}</td><td>{SIT[l.situacao] ?? l.situacao}</td><td>{l.observacao ?? '—'}</td></tr>)}</tbody></table>
        {lidos.length === 0 && <div className="vazio">Nenhuma leitura nesta sessão.</div>}</div>
    </>
  )
}
