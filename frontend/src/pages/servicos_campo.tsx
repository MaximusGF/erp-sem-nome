import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'
import { executarAcao, pendentes, registrarSwCampo, sincronizar, situacaoSinal } from '../filaOffline' // claude-2 — V10-SER-03

/** Serviços — OS em campo (despacho, visitas, pausas, validação do pós-venda) e aceite do cliente com pendências. */
const S = '/servicos'

function useExec(depois: () => void) {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async (fn: () => Promise<unknown>, msg = 'Registrado.') => {
    try { setErro(''); setOk(''); const r: any = await fn(); setOk(r && typeof r === 'object' && 'mensagem' in r ? r.mensagem : msg); depois(); return r ?? true } catch (e: any) { setErro(e.message); return null }
  }
  return { erro, ok, exec }
}

// claude-2 — V10-SER-03: ações feitas sem rede ficam na fila local e são reenviadas (mesma chave = nunca duplica)
function FilaOffline({ aoSincronizar }: { aoSincronizar: () => void }) {
  const [n, setN] = useState(0)
  const [msg, setMsg] = useState('')
  const [online, setOnline] = useState(navigator.onLine)
  const [enviando, setEnviando] = useState(false)
  const contar = useCallback(() => { pendentes().then(l => setN(l.length)).catch(() => setN(0)) }, [])
  const enviar = useCallback(async () => {
    setEnviando(true)
    try {
      const r = await sincronizar()
      setN(r.restantes)
      if (r.enviadas || r.recusadas) { setMsg(`${r.enviadas} ação(ões) enviada(s)${r.recusadas ? `, ${r.recusadas} recusada(s) pelo sistema` : ''}.`); aoSincronizar() }
    } finally { setEnviando(false) }
  }, [aoSincronizar])
  useEffect(() => {
    registrarSwCampo(); contar(); enviar()
    const ligou = () => { setOnline(true); enviar() }, caiu = () => setOnline(false)
    const ficha = window.setInterval(contar, 4000)
    window.addEventListener('online', ligou); window.addEventListener('offline', caiu)
    return () => { window.removeEventListener('online', ligou); window.removeEventListener('offline', caiu); window.clearInterval(ficha) }
  }, [contar, enviar])
  const sit = situacaoSinal(online, n, enviando)
  const rotulo = { SEM_SINAL: 'Sem sinal', SINCRONIZANDO: 'Sincronizando', SINCRONIZADO: 'Sincronizado' }[sit]
  return <div className={sit === 'SINCRONIZADO' ? 'ok' : 'aviso'} role="status" data-testid="indicador-sinal">
    <strong>{rotulo}</strong>
    {n > 0 && <> — {n} ação(ões) guardada(s) no aparelho aguardando envio. {online && <button className="pequeno" onClick={enviar}>Enviar agora</button>}</>}
    {msg && <> {msg}</>}
  </div>
}

function usePedido() {
  const [p, setP] = useState<{ titulo: string; rotulo: string; minimo: number; fn: (t: string) => Promise<unknown> } | null>(null)
  const [t, setT] = useState('')
  const el = p && <Modal titulo={p.titulo} onFechar={() => setP(null)} estreito>
    <label>{p.rotulo} (mínimo {p.minimo} caracteres)<textarea rows={3} value={t} onChange={e => setT(e.target.value)} /></label>
    <div className="botoes"><button className="primario" disabled={t.trim().length < p.minimo} onClick={async () => { if (await p.fn(t)) { setP(null); setT('') } }}>Confirmar</button></div>
  </Modal>
  return { pedir: (x: NonNullable<typeof p>) => { setT(''); setP(x) }, el }
}

async function sha256(texto: string) {
  const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(texto))
  return Array.from(new Uint8Array(b)).map(x => x.toString(16).padStart(2, '0')).join('')
}

export function CampoServicos() {
  const { pode } = useAuth()
  const [ordens, setOrdens] = useState<any[]>([])
  const [sel, setSel] = useState<number | null>(null)
  const [d, setD] = useState<any | null>(null)
  useEffect(() => { api<any>(`${S}/ordens`).then(r => setOrdens(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setOrdens([])) }, [])
  const carregar = useCallback(() => { if (sel) api(`${S}/ordens/${sel}/campo`).then(setD).catch(() => setD(null)) }, [sel])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, exec } = useExec(carregar)
  const { pedir, el } = usePedido()
  const [tar, setTar] = useState<any[] | null>(null)
  const [dec, setDec] = useState<any | null>(null)
  const [cons, setCons] = useState<{ produto_id: string; quantidade: string } | null>(null) // claude-2 — V10-SER-03
  const base = (r: string) => `${S}/ordens/${sel}${r}`
  const aberto = d?.aceites.find((a: any) => ['SOLICITADO', 'PENDENCIAS'].includes(a.status))
  const visitaAberta = d?.visitas.some((v: any) => !v.saida)
  // claude-2 — V10-SER-03: entrada, saída, pausa, retomada e consumo passam pela fila (chave única, reenvio idempotente)
  const acao = (tipo: 'ENTRADA' | 'SAIDA' | 'PAUSAR' | 'RETOMAR' | 'CONSUMIR', dados: Record<string, unknown>, msg: string) =>
    exec(async () => {
      const r = await executarAcao(sel!, tipo, dados)
      if (r.estado === 'ERRO') throw new Error(r.detalhe)
      if (r.estado === 'FILA') return { mensagem: 'Sem sinal: ação guardada no aparelho; será enviada quando a rede voltar.' }
    }, msg)
  const entrada = () => {
    if (navigator.geolocation) navigator.geolocation.getCurrentPosition(p => acao('ENTRADA', { latitude: p.coords.latitude, longitude: p.coords.longitude }, 'Entrada registrada.'), () => acao('ENTRADA', {}, 'Entrada registrada.'), { timeout: 5000 })
    else acao('ENTRADA', {}, 'Entrada registrada.')
  }
  return (
    <>
      <div className="topo"><h1>Serviço em campo e aceite</h1></div>
      <p className="muted">Despacho confere as habilidades do técnico. Localização é opcional. Concluir não encerra o chamado: o pós-venda valida (ou reabre). Rejeição do cliente vira pendência e não apaga o serviço executado.</p>
      <div className="filtros"><label>OS<select value={sel ?? ''} onChange={e => setSel(Number(e.target.value) || null)}><option value="">Escolha…</option>
        {ordens.map(o => <option key={o.id} value={o.id}>OS {o.numero} — {o.cliente ?? o.cliente_nome ?? ''} ({rotuloCodigo(o.estado)})</option>)}</select></label></div>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}{el}
      <FilaOffline aoSincronizar={carregar} />
      {d && <>
        <p>OS {d.numero}: <Situacao s={d.estado} /> · validação {rotuloCodigo(d.validacao)}{d.despachada_em && ` · despachada em ${new Date(d.despachada_em).toLocaleString('pt-BR')}`}
          {d.em_pausa && <strong> · em pausa</strong>}{d.reaberturas > 0 && ` · ${d.reaberturas} reabertura(s)`}</p>
        <div className="botoes">
          {['ABERTA', 'AGENDADA'].includes(d.estado) && pode('SRV_ORDENS', 'alterar') && <button onClick={() => setTar(d.tarefas.map((t: any) => ({ atividade_id: t.atividade_id, atividade: t.atividade, habilidade: t.habilidade ?? '', tempo_previsto_min: t.tempo_previsto_min ?? 60 })))}>Tarefas e habilidades</button>}
          {d.estado === 'AGENDADA' && !d.despachada_em && <button className="primario" onClick={() => exec(() => api(base('/campo/despachar'), { body: {} }), 'Despachada.')}>Despachar</button>}
          {['AGENDADA', 'EM_EXECUCAO'].includes(d.estado) && !visitaAberta && (d.estado === 'EM_EXECUCAO' || d.despachada_em) && <button className="primario" onClick={entrada}>Registrar entrada</button>}
          {visitaAberta && <button onClick={() => acao('SAIDA', {}, 'Saída registrada.')}>Registrar saída</button>}
          {d.estado === 'EM_EXECUCAO' && !d.em_pausa && <button onClick={() => pedir({ titulo: 'Pausar', rotulo: 'Motivo', minimo: 10, fn: t => acao('PAUSAR', { motivo: t }, 'Pausada.') })}>Pausar</button>}
          {d.em_pausa && <button onClick={() => acao('RETOMAR', {}, 'Retomada.')}>Retomar</button>}
          {d.estado === 'EM_EXECUCAO' && <button onClick={() => setCons({ produto_id: '', quantidade: '1' })}>Consumir peça</button>}
          {d.estado === 'EM_EXECUCAO' && <button className="primario" onClick={() => exec(() => api(base('/campo/concluir'), { body: {} }), 'Concluída: validação solicitada ao pós-venda.')}>Concluir</button>}
          {d.validacao === 'SOLICITADA' && pode('SRV_ORDENS', 'aprovar') && <>
            <button className="primario" onClick={() => pedir({ titulo: 'Validar serviço', rotulo: 'Parecer', minimo: 10, fn: t => exec(() => api(base('/campo/validar'), { body: { aprovado: true, parecer: t } }), 'Validado.') })}>Validar</button>
            <button className="perigo" onClick={() => pedir({ titulo: 'Reprovar e reabrir', rotulo: 'Parecer', minimo: 10, fn: t => exec(() => api(base('/campo/validar'), { body: { aprovado: false, parecer: t } }), 'Reaberta.') })}>Reprovar (reabrir)</button></>}
          {d.estado === 'CONCLUIDA' && d.validacao === 'VALIDADA' && !aberto && pode('SRV_ORDENS', 'aprovar') && <button className="primario" onClick={() => exec(() => api(base('/aceites'), { body: {} }), 'Aceite solicitado.')}>Solicitar aceite do cliente</button>}
          {aberto?.status === 'SOLICITADO' && <button className="primario" onClick={() => setDec({ resultado: 'ACEITO', responsavel_aceite: '', documento_responsavel: '', assinatura: '', checklist: [{ item: '', resultado: 'OK', foto: null }], ressalvas: [], motivo: '', observacao: '' })}>Registrar aceite</button>}
        </div>
        <h3>Tarefas</h3>
        <table><thead><tr><th>Atividade</th><th>Habilidade</th><th>Tempo previsto</th><th>Situação</th></tr></thead>
          <tbody>{d.tarefas.map((t: any) => <tr key={t.atividade_id}><td>{t.atividade}</td><td>{t.habilidade ?? '—'}</td><td>{t.tempo_previsto_min ? `${t.tempo_previsto_min} min` : '—'}</td><td><Situacao s={t.estado} /></td></tr>)}</tbody></table>
        <h3>Visitas</h3>
        <table><thead><tr><th>Entrada</th><th>Saída</th><th>Localização</th><th>Ocorrência</th></tr></thead>
          <tbody>{d.visitas.map((v: any) => <tr key={v.id}><td>{new Date(v.entrada).toLocaleString('pt-BR')}</td><td>{v.saida ? new Date(v.saida).toLocaleString('pt-BR') : 'em campo'}</td>
            <td>{v.latitude != null ? `${v.latitude.toFixed(4)}, ${v.longitude.toFixed(4)}` : '—'}</td><td>{v.ocorrencia ?? ''}</td></tr>)}</tbody></table>
        {d.pausas.length > 0 && <p className="muted">Pausas: {d.pausas.map((p: any) => `${new Date(p.inicio).toLocaleString('pt-BR')}${p.fim ? ` a ${new Date(p.fim).toLocaleTimeString('pt-BR')}` : ' (em curso)'} — ${p.motivo}`).join(' · ')}</p>}
        <h3>Aceites</h3>
        {d.aceites.map((a: any) => <div key={a.id} className="card" style={{ marginBottom: 8 }}>
          <strong>Tentativa {a.tentativa}</strong> — <Situacao s={a.status} /> {a.resultado && rotuloCodigo(a.resultado)} {a.responsavel_aceite && `por ${a.responsavel_aceite}`} {a.data && `em ${new Date(a.data).toLocaleString('pt-BR')}`}
          {a.motivo && <p className="muted">{a.motivo}</p>}
          {a.checklist.length > 0 && <p>{a.checklist.map((i: any) => `${i.item}: ${i.resultado}`).join(' · ')}</p>}
          {a.ressalvas.map((r: any) => <div key={r.id}>{r.descricao} → {r.acao} (até {dataBR(r.prazo)}) — <Situacao s={r.estado} />{r.evidencia && ` (${r.evidencia})`}
            {r.estado === 'ABERTA' && <button onClick={() => pedir({ titulo: 'Resolver ressalva', rotulo: 'Evidência', minimo: 10, fn: t => exec(() => api(base(`/aceites/${a.id}/ressalvas/${r.id}/resolver`), { body: { evidencia: t } }), 'Ressalva resolvida.') })}>Resolver</button>}</div>)}
          {a.documentos.length > 0 && <p className="muted">Documentos: {a.documentos.map((x: any) => `${x.tipo} v${x.versao} ${x.nome} (${x.sha256.slice(0, 10)}…)`).join(' · ')}</p>}
          {a.status === 'SOLICITADO' && <input type="file" onChange={async e => { const f = e.target.files?.[0]; if (!f) return; const form = new FormData(); form.append('tipo', 'TERMO'); form.append('arquivo', f); await exec(() => api(base(`/aceites/${a.id}/documentos`), { form }), 'Documento anexado.'); e.target.value = '' }} />}
          {a.status === 'PENDENCIAS' && <button onClick={() => exec(() => api(base(`/aceites/${a.id}/encerrar-pendencias`), { body: {} }), 'Pendências encerradas.')}>Encerrar pendências</button>}
        </div>)}
      </>}
      {cons && <Modal titulo="Consumir peça" onFechar={() => setCons(null)} estreito>
        <label>Código do produto (número)<input inputMode="numeric" value={cons.produto_id} onChange={e => setCons({ ...cons, produto_id: e.target.value })} /></label>
        <label>Quantidade<input inputMode="decimal" value={cons.quantidade} onChange={e => setCons({ ...cons, quantidade: e.target.value })} /></label>
        <div className="botoes"><button className="primario" disabled={!Number(cons.produto_id) || !(Number(cons.quantidade) > 0)} onClick={async () => {
          if (await acao('CONSUMIR', { produto_id: Number(cons.produto_id), quantidade: cons.quantidade }, 'Consumo registrado.')) setCons(null)
        }}>Registrar consumo</button></div>
      </Modal>}
      {tar && <Modal titulo="Tarefas e habilidades" onFechar={() => setTar(null)}>
        {tar.map((t, k) => <div key={k} className="filtros"><span>{t.atividade}</span>
          <input placeholder="Habilidade (ex.: INSTALACAO)" value={t.habilidade} onChange={e => setTar(tar.map((x, j) => j === k ? { ...x, habilidade: e.target.value } : x))} />
          <input type="number" value={t.tempo_previsto_min} onChange={e => setTar(tar.map((x, j) => j === k ? { ...x, tempo_previsto_min: Number(e.target.value) } : x))} /> min</div>)}
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(base('/campo/tarefas'), { method: 'PUT', body: { tarefas: tar.map(({ atividade, ...x }) => x) } }), 'Tarefas salvas.')) setTar(null) }}>Salvar</button></div>
      </Modal>}
      {dec && <Modal titulo="Aceite do cliente" onFechar={() => setDec(null)} largo>
        <div className="form">
          <label className="span1">Resultado<select value={dec.resultado} onChange={e => setDec({ ...dec, resultado: e.target.value })}>
            <option value="ACEITO">Aceito</option><option value="ACEITO_COM_RESSALVA">Aceito com ressalva</option><option value="REJEITADO">Rejeitado</option></select></label>
          <label className="span2">Responsável<input value={dec.responsavel_aceite} onChange={e => setDec({ ...dec, responsavel_aceite: e.target.value })} /></label>
          <label className="span1">Documento<input value={dec.documento_responsavel} onChange={e => setDec({ ...dec, documento_responsavel: e.target.value })} /></label>
          <label className="span4">Assinatura (nome digitado pelo responsável)<input value={dec.assinatura} onChange={e => setDec({ ...dec, assinatura: e.target.value })} /></label>
          {dec.resultado === 'REJEITADO' && <label className="span4">Motivo da rejeição<textarea rows={2} value={dec.motivo} onChange={e => setDec({ ...dec, motivo: e.target.value })} /></label>}
        </div>
        <h4>Checklist</h4>
        {dec.checklist.map((i: any, k: number) => <div key={k} className="filtros">
          <input placeholder="Item" value={i.item} onChange={e => setDec({ ...dec, checklist: dec.checklist.map((x: any, j: number) => j === k ? { ...x, item: e.target.value } : x) })} />
          <select value={i.resultado} onChange={e => setDec({ ...dec, checklist: dec.checklist.map((x: any, j: number) => j === k ? { ...x, resultado: e.target.value } : x) })}><option>OK</option><option>NOK</option><option>NA</option></select>
          <input type="file" accept="image/*" onChange={async e => { const f = e.target.files?.[0]; if (!f) return; const h = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', await f.arrayBuffer()))).map(x => x.toString(16).padStart(2, '0')).join(''); setDec({ ...dec, checklist: dec.checklist.map((x: any, j: number) => j === k ? { ...x, foto_sha256: h } : x) }) }} />
          {i.foto_sha256 && <code>{i.foto_sha256.slice(0, 10)}…</code>}</div>)}
        <button onClick={() => setDec({ ...dec, checklist: [...dec.checklist, { item: '', resultado: 'OK' }] })}>+ Item</button>
        {dec.resultado !== 'ACEITO' && <><h4>Ressalvas / pendências</h4>
          {dec.ressalvas.map((r: any, k: number) => <div key={k} className="filtros">
            <input placeholder="Descrição" value={r.descricao} onChange={e => setDec({ ...dec, ressalvas: dec.ressalvas.map((x: any, j: number) => j === k ? { ...x, descricao: e.target.value } : x) })} />
            <input placeholder="Ação" value={r.acao} onChange={e => setDec({ ...dec, ressalvas: dec.ressalvas.map((x: any, j: number) => j === k ? { ...x, acao: e.target.value } : x) })} />
            <input type="date" value={r.prazo} onChange={e => setDec({ ...dec, ressalvas: dec.ressalvas.map((x: any, j: number) => j === k ? { ...x, prazo: e.target.value } : x) })} />
            <input placeholder="Assumida por" value={r.assinatura ?? ''} onChange={e => setDec({ ...dec, ressalvas: dec.ressalvas.map((x: any, j: number) => j === k ? { ...x, assinatura: e.target.value } : x) })} /></div>)}
          <button onClick={() => setDec({ ...dec, ressalvas: [...dec.ressalvas, { descricao: '', acao: '', prazo: hoje(), assinatura: '' }] })}>+ Ressalva</button></>}
        <div className="botoes"><button className="primario" onClick={async () => {
          const corpo = { ...dec, checklist: dec.checklist.map(({ foto, ...x }: any) => x), motivo: dec.motivo || null, documento_responsavel: dec.documento_responsavel || null }
          if (!corpo.assinatura) corpo.assinatura = await sha256(dec.responsavel_aceite)
          if (await exec(() => api(base(`/aceites/${aberto.id}/decidir`), { body: corpo }), 'Aceite registrado.')) setDec(null)
        }}>Registrar</button></div>
      </Modal>}
    </>
  )
}
