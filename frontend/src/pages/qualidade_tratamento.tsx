import { LinhaEtapas } from '../components/Fluxo'
import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Qualidade — tratamento da NC (WF-06) e eficácia da CAPA (v6 IJPX-007/008). */
const Q = '/qualidade'
const FASES = ['REGISTRADA', 'CONTIDA', 'EM_INVESTIGACAO', 'EM_CORRECAO', 'AGUARDANDO_EFICACIA', 'EFICAZ', 'ENCERRADA']
const METODOS = ['CINCO_PORQUES', 'ISHIKAWA', 'PDCA', 'A3', 'OITO_D', 'FMEA', 'ANALISE_DADOS']

function useExec(depois: () => void) {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async (fn: () => Promise<unknown>, msg = 'Registrado.') => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); depois(); return r ?? true } catch (e: any) { setErro(e.message); return null }
  }
  return { erro, ok, exec }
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

export function TratamentoNC() {
  const { pode } = useAuth()
  const [ncs, setNcs] = useState<any[]>([])
  const [sel, setSel] = useState<number | null>(null)
  const [t, setT] = useState<any | null>(null)
  const [capas, setCapas] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [lotes, setLotes] = useState<any[]>([])
  useEffect(() => {
    api<any>(`${Q}/nao-conformidades`).then(r => setNcs(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setNcs([]))
    api<any[]>('/usuarios').then(setUsuarios).catch(() => setUsuarios([]))
    api<any>('/estoque/lotes').then(r => setLotes(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setLotes([]))
  }, [])
  const carregar = useCallback(() => {
    if (!sel) return
    api(`${Q}/nao-conformidades/${sel}/tratamento`).then(setT).catch(() => setT(null))
    api<any>(`${Q}/capas?nao_conformidade_id=${sel}`).then(r => setCapas((Array.isArray(r) ? r : r.itens ?? []).filter((c: any) => c.nao_conformidade_id === sel))).catch(() => setCapas([]))
  }, [sel])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, exec } = useExec(carregar)
  const { pedir, el } = usePedido()
  const [reg, setReg] = useState<any | null>(null)
  const [cont, setCont] = useState<any | null>(null)
  const [causa, setCausa] = useState<any | null>(null)
  const nc = ncs.find(n => n.id === sel)
  const base = (rota: string) => `${Q}/nao-conformidades/${sel}/tratamento${rota}`
  const v = t?.versao
  return (
    <>
      <div className="topo"><h1>Tratamento da não conformidade</h1></div>
      <p className="muted">Registrada → contida → em investigação → em correção → aguardando eficácia → eficaz → encerrada; recorrência reabre. O estoque bloqueia só os lotes afetados, e só a partir da gravidade média. O bloqueio sai apenas com a CAPA comprovada eficaz.</p>
      <div className="filtros"><label>Não conformidade<select value={sel ?? ''} onChange={e => setSel(Number(e.target.value) || null)}><option value="">Escolha…</option>
        {ncs.map(n => <option key={n.id} value={n.id}>NC {n.numero} — {n.descricao?.slice(0, 60)} ({rotuloCodigo(n.severidade)}, {rotuloCodigo(n.status)})</option>)}</select></label></div>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}{el}
      {sel && t && !t.registrado && pode('QUA_NC', 'alterar') && <div className="botoes">
        <button className="primario" onClick={() => setReg({ detectado_em: new Date().toISOString().slice(0, 16), itens: [{ produto_id: nc?.produto_id ?? null, lote_id: nc?.lote_id ?? null, quantidade: Number(nc?.quantidade ?? 0), serie: '', atividade: nc?.servico_afetado ?? '' }] })}>Registrar tratamento</button></div>}
      {t?.registrado && <>
        <LinhaEtapas titulo="Fases do tratamento" estado={t.fase === 'REABERTA' ? 'EM_INVESTIGACAO' : t.fase} rotulo={t.fase === 'REABERTA' ? 'reaberta por recorrência' : undefined}
          etapas={FASES.map(f => ({ nome: rotuloCodigo(f), estados: [f] }))} />
        <p>Gravidade: <strong>{rotuloCodigo(t.gravidade)}</strong> · detectada em {new Date(t.detectado_em).toLocaleString('pt-BR')}
          {t.capa_numero && ` · CAPA ${t.capa_numero} (${rotuloCodigo(t.capa_status)})`}{t.reaberturas > 0 && ` · ${t.reaberturas} reabertura(s)`}</p>
        <div className="botoes">
          {t.fase === 'REGISTRADA' && <button className="primario" onClick={() => setCont({ contencoes: [{ acao: '', responsavel_id: usuarios[0]?.id, prazo: hoje() }] })}>Conter</button>}
          {['CONTIDA', 'EM_INVESTIGACAO', 'REABERTA'].includes(t.fase) && <button onClick={() => setCausa({ metodo: 'CINCO_PORQUES', hipotese: '', prova: '' })}>+ Hipótese de causa</button>}
          {t.fase === 'CONTIDA' && <button className="primario" onClick={() => exec(() => api(base('/investigar'), { body: { versao: v } }), 'Em investigação.')}>Investigar</button>}
          {['EM_INVESTIGACAO', 'REABERTA'].includes(t.fase) && capas.map(c => <button key={c.id} className="primario" onClick={() => exec(() => api(base('/plano'), { body: { capa_id: c.id, versao: v } }), 'Plano aprovado: em correção.')}>Aprovar plano CAPA {c.numero}</button>)}
          {['EM_INVESTIGACAO', 'REABERTA'].includes(t.fase) && capas.length === 0 && <span className="muted">Abra a CAPA da NC em Qualidade → CAPA para aprovar o plano.</span>}
          {t.fase === 'EM_CORRECAO' && <button className="primario" onClick={() => exec(() => api(base('/submeter-eficacia'), { body: { versao: v } }), 'Aguardando eficácia.')}>Ações concluídas: aguardar eficácia</button>}
          {t.liberacao_autorizada && t.itens.some((i: any) => i.bloqueou && !i.liberado_em) && <button className="primario" onClick={() => pedir({ titulo: 'Retirar bloqueio dos lotes', rotulo: 'Justificativa', minimo: 15,
            fn: x => exec(() => api(base('/liberar'), { body: { motivo: x, versao: v } }), 'Bloqueio retirado.') })}>Retirar bloqueio (controlado)</button>}
          {['EFICAZ', 'ENCERRADA', 'AGUARDANDO_EFICACIA'].includes(t.fase) && <button className="perigo" onClick={() => pedir({ titulo: 'Reabrir por recorrência', rotulo: 'Recorrência observada', minimo: 15,
            fn: x => exec(() => api(base('/reabrir'), { body: { motivo: x, versao: v } }), 'Reaberta.') })}>Reabrir (recorrência)</button>}
          {t.fase !== 'ENCERRADA' && pode('QUA_NC', 'analisar') && <select value="" onChange={e => e.target.value && pedir({ titulo: `Reclassificar para ${rotuloCodigo(e.target.value)}`, rotulo: 'Justificativa', minimo: 15,
            fn: x => exec(() => api(base('/reclassificar'), { body: { gravidade: e.target.value, justificativa: x, versao: v } }), 'Reclassificada.') })}>
            <option value="">Reclassificar gravidade…</option>{['BAIXA', 'MEDIA', 'ALTA', 'CRITICA'].filter(g => g !== t.gravidade).map(g => <option key={g} value={g}>{rotuloCodigo(g)}</option>)}</select>}
        </div>
        <h3>Itens afetados</h3>
        <table><thead><tr><th>Lote</th><th>Série</th><th>Atividade</th><th>Quantidade</th><th>Bloqueio</th></tr></thead>
          <tbody>{t.itens.map((i: any) => <tr key={i.id}><td>{lotes.find(l => l.id === i.lote_id)?.numero ?? i.lote_id ?? '—'}</td><td>{i.serie ?? '—'}</td><td>{i.atividade ?? '—'}</td><td>{i.quantidade}</td>
            <td>{i.bloqueou ? (i.liberado_em ? `liberado em ${dataBR(i.liberado_em)}` : 'bloqueado') : 'sem bloqueio'}</td></tr>)}</tbody></table>
        <h3>Contenção</h3>
        <table><thead><tr><th>Ação</th><th>Responsável</th><th>Prazo</th><th>Situação</th><th></th></tr></thead>
          <tbody>{t.contencoes.map((c: any) => <tr key={c.id}><td>{c.acao}</td><td>{c.responsavel}</td><td>{dataBR(c.prazo)}</td><td><Situacao s={c.status} />{c.evidencia && <div className="muted">{c.evidencia}</div>}</td>
            <td>{c.status === 'PENDENTE' && <button onClick={() => pedir({ titulo: 'Concluir contenção', rotulo: 'Evidência', minimo: 10,
              fn: x => exec(() => api(base(`/contencoes/${c.id}/concluir`), { body: { evidencia: x } }), 'Contenção concluída.') })}>Concluir</button>}</td></tr>)}</tbody></table>
        <h3>Causas</h3>
        <table><thead><tr><th>Método</th><th>Hipótese</th><th>Prova</th><th>Situação</th><th></th></tr></thead>
          <tbody>{t.causas.map((c: any) => <tr key={c.id}><td>{rotuloCodigo(c.metodo)}</td><td>{c.hipotese}</td><td>{c.prova}</td><td><Situacao s={c.status} /></td>
            <td>{c.status === 'HIPOTESE' && ['EM_INVESTIGACAO', 'REABERTA'].includes(t.fase) && <>
              <button onClick={() => exec(() => api(base(`/causas/${c.id}/avaliar`), { body: { confirmada: true } }), 'Causa confirmada.')}>Confirmar</button>
              <button onClick={() => exec(() => api(base(`/causas/${c.id}/avaliar`), { body: { confirmada: false } }), 'Causa descartada.')}>Descartar</button></>}</td></tr>)}</tbody></table>
        {t.verificacoes.length > 0 && <><h3>Verificações de eficácia</h3>
          <table><thead><tr><th>Data</th><th>Período</th><th>Amostra</th><th>Ocorrências</th><th>Resultado</th><th>Avaliador</th></tr></thead>
            <tbody>{t.verificacoes.map((x: any) => <tr key={x.id}><td>{dataBR(x.data)}</td><td>{dataBR(x.periodo_inicio)} a {dataBR(x.periodo_fim)}</td><td>{x.amostra}</td><td>{x.ocorrencias}</td><td><Situacao s={x.resultado} /></td><td>{x.avaliador}</td></tr>)}</tbody></table></>}
        {t.reclassificacoes.length > 0 && <p className="muted">Reclassificações: {t.reclassificacoes.map((r: any) => `${r.de} → ${r.para} (${r.justificativa})`).join(' · ')}</p>}
      </>}
      {reg && <Modal titulo="Registrar tratamento" onFechar={() => setReg(null)} largo>
        <label>Detectada em<input type="datetime-local" value={reg.detectado_em} onChange={e => setReg({ ...reg, detectado_em: e.target.value })} /></label>
        <table><thead><tr><th>Lote</th><th>Série</th><th>Atividade</th><th>Quantidade</th><th></th></tr></thead>
          <tbody>{reg.itens.map((i: any, k: number) => <tr key={k}>
            <td><select value={i.lote_id ?? ''} onChange={e => { const l = lotes.find(x => x.id === Number(e.target.value)); setReg({ ...reg, itens: reg.itens.map((x: any, j: number) => j === k ? { ...x, lote_id: l?.id ?? null, produto_id: l?.produto_id ?? x.produto_id } : x) }) }}>
              <option value="">—</option>{lotes.map(l => <option key={l.id} value={l.id}>{l.numero}</option>)}</select></td>
            <td><input value={i.serie} onChange={e => setReg({ ...reg, itens: reg.itens.map((x: any, j: number) => j === k ? { ...x, serie: e.target.value } : x) })} /></td>
            <td><input value={i.atividade} onChange={e => setReg({ ...reg, itens: reg.itens.map((x: any, j: number) => j === k ? { ...x, atividade: e.target.value } : x) })} /></td>
            <td><input type="number" value={i.quantidade} onChange={e => setReg({ ...reg, itens: reg.itens.map((x: any, j: number) => j === k ? { ...x, quantidade: Number(e.target.value) } : x) })} /></td>
            <td><button className="perigo" onClick={() => setReg({ ...reg, itens: reg.itens.filter((_: any, j: number) => j !== k) })}>×</button></td></tr>)}</tbody></table>
        <div className="botoes"><button onClick={() => setReg({ ...reg, itens: [...reg.itens, { produto_id: null, lote_id: null, quantidade: 0, serie: '', atividade: '' }] })}>+ Item</button>
          <button className="primario" onClick={async () => {
            const corpo = { detectado_em: new Date(reg.detectado_em).toISOString(), itens: reg.itens.map((i: any) => ({ ...i, serie: i.serie || null, atividade: i.atividade || null })) }
            if (await exec(() => api(`${Q}/nao-conformidades/${sel}/tratamento`, { body: corpo }), 'Tratamento registrado.')) setReg(null)
          }}>Registrar</button></div>
      </Modal>}
      {cont && <Modal titulo="Ações de contenção" onFechar={() => setCont(null)} largo>
        {cont.contencoes.map((c: any, k: number) => <div key={k} className="filtros">
          <input placeholder="Ação" value={c.acao} onChange={e => setCont({ contencoes: cont.contencoes.map((x: any, j: number) => j === k ? { ...x, acao: e.target.value } : x) })} />
          <select value={c.responsavel_id} onChange={e => setCont({ contencoes: cont.contencoes.map((x: any, j: number) => j === k ? { ...x, responsavel_id: Number(e.target.value) } : x) })}>
            {usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select>
          <input type="date" value={c.prazo} onChange={e => setCont({ contencoes: cont.contencoes.map((x: any, j: number) => j === k ? { ...x, prazo: e.target.value } : x) })} /></div>)}
        <div className="botoes"><button onClick={() => setCont({ contencoes: [...cont.contencoes, { acao: '', responsavel_id: usuarios[0]?.id, prazo: hoje() }] })}>+ Ação</button>
          <button className="primario" onClick={async () => { if (await exec(() => api(base('/conter'), { body: { ...cont, versao: v } }), 'Contida.')) setCont(null) }}>Conter</button></div>
      </Modal>}
      {causa && <Modal titulo="Hipótese de causa" onFechar={() => setCausa(null)}>
        <label>Método<select value={causa.metodo} onChange={e => setCausa({ ...causa, metodo: e.target.value })}>{METODOS.map(m => <option key={m} value={m}>{rotuloCodigo(m)}</option>)}</select></label>
        <label>Hipótese<textarea rows={2} value={causa.hipotese} onChange={e => setCausa({ ...causa, hipotese: e.target.value })} /></label>
        <label>Prova / evidência<textarea rows={2} value={causa.prova} onChange={e => setCausa({ ...causa, prova: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(base('/causas'), { body: causa }), 'Hipótese registrada.')) setCausa(null) }}>Registrar</button></div>
      </Modal>}
    </>
  )
}

export function EficaciaCapa() {
  const { pode } = useAuth()
  const [capas, setCapas] = useState<any[]>([])
  const [sel, setSel] = useState<number | null>(null)
  const [d, setD] = useState<any | null>(null)
  const [usuarios, setUsuarios] = useState<any[]>([])
  useEffect(() => {
    api<any>(`${Q}/capas`).then(r => setCapas(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setCapas([]))
    api<any[]>('/usuarios').then(setUsuarios).catch(() => setUsuarios([]))
  }, [])
  const carregar = useCallback(() => { if (sel) api(`${Q}/capas/${sel}/eficacia`).then(setD).catch(() => setD(null)) }, [sel])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, exec } = useExec(carregar)
  const [ver, setVer] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Eficácia da CAPA</h1></div>
      <p className="muted">Implementado não é eficaz: a verificação exige amostra e período depois da última ação (alta/crítica: mínimo 5 amostras em 14 dias) e verificador independente.</p>
      <div className="filtros"><label>CAPA<select value={sel ?? ''} onChange={e => setSel(Number(e.target.value) || null)}><option value="">Escolha…</option>
        {capas.map(c => <option key={c.id} value={c.id}>CAPA {c.numero} — {c.titulo} ({rotuloCodigo(c.status)})</option>)}</select></label></div>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}
      {d && <>
        <p>Situação: <Situacao s={d.status} />{d.eficaz != null && (d.eficaz ? ' · eficaz' : ' · ineficaz')}</p>
        <h3>Ações</h3>
        <table><thead><tr><th>Ação</th><th>Tipo</th><th>Situação</th><th>Concluída</th></tr></thead>
          <tbody>{d.acoes.map((a: any) => <tr key={a.id}><td>{a.descricao}</td>
            <td>{pode('QUA_CAPA', 'alterar') ? <select value={a.tipo ?? ''} onChange={e => e.target.value && exec(() => api(`${Q}/capas/${d.capa_id}/acoes/${a.id}/tipo`, { method: 'PUT', body: { tipo: e.target.value } }), 'Tipo registrado.')}>
              <option value="">—</option><option value="CORRETIVA">Corretiva</option><option value="PREVENTIVA">Preventiva</option></select> : rotuloCodigo(a.tipo ?? '')}</td>
            <td><Situacao s={a.status} /></td><td>{a.concluida_em ? dataBR(a.concluida_em) : '—'}</td></tr>)}</tbody></table>
        {d.status === 'EM_VERIFICACAO' && pode('QUA_CAPA', 'verificar') && <div className="botoes"><button className="primario" onClick={() => setVer({ periodo_inicio: hoje(), periodo_fim: hoje(), amostra: 5, ocorrencias: 0, resultado: 'EFICAZ', evidencia: '', nova: { descricao: '', responsavel_id: usuarios[0]?.id, prazo: hoje() } })}>Verificar eficácia</button></div>}
        <h3>Verificações</h3>
        <table><thead><tr><th>Data</th><th>Período</th><th>Amostra</th><th>Ocorrências</th><th>Resultado</th><th>Avaliador</th><th>Evidência</th></tr></thead>
          <tbody>{d.verificacoes.map((x: any, k: number) => <tr key={k}><td>{dataBR(x.data)}</td><td>{dataBR(x.periodo_inicio)} a {dataBR(x.periodo_fim)}</td><td>{x.amostra}</td><td>{x.ocorrencias}</td>
            <td><Situacao s={x.resultado} /></td><td>{x.avaliador}</td><td>{x.evidencia}</td></tr>)}</tbody></table>
        {d.reaberturas.length > 0 && <><h3>Reaberturas</h3><ul>{d.reaberturas.map((r: any, k: number) => <li key={k}>{dataBR(r.data)} — {r.motivo} ({r.por})</li>)}</ul></>}
      </>}
      {ver && <Modal titulo="Verificação de eficácia" onFechar={() => setVer(null)}>
        <label>Início da observação<input type="date" value={ver.periodo_inicio} onChange={e => setVer({ ...ver, periodo_inicio: e.target.value })} /></label>
        <label>Fim da observação<input type="date" value={ver.periodo_fim} onChange={e => setVer({ ...ver, periodo_fim: e.target.value })} /></label>
        <label>Amostra<input type="number" value={ver.amostra} onChange={e => setVer({ ...ver, amostra: Number(e.target.value) })} /></label>
        <label>Ocorrências na amostra<input type="number" value={ver.ocorrencias} onChange={e => setVer({ ...ver, ocorrencias: Number(e.target.value) })} /></label>
        <label>Resultado<select value={ver.resultado} onChange={e => setVer({ ...ver, resultado: e.target.value })}><option value="EFICAZ">Eficaz</option><option value="INEFICAZ">Ineficaz</option></select></label>
        <label>Evidência<textarea rows={2} value={ver.evidencia} onChange={e => setVer({ ...ver, evidencia: e.target.value })} /></label>
        {ver.resultado === 'INEFICAZ' && <><strong>Nova ação</strong>
          <input placeholder="Descrição" value={ver.nova.descricao} onChange={e => setVer({ ...ver, nova: { ...ver.nova, descricao: e.target.value } })} />
          <select value={ver.nova.responsavel_id} onChange={e => setVer({ ...ver, nova: { ...ver.nova, responsavel_id: Number(e.target.value) } })}>{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select>
          <input type="date" value={ver.nova.prazo} onChange={e => setVer({ ...ver, nova: { ...ver.nova, prazo: e.target.value } })} /></>}
        <div className="botoes"><button className="primario" onClick={async () => {
          const corpo = { periodo_inicio: ver.periodo_inicio, periodo_fim: ver.periodo_fim, amostra: ver.amostra, ocorrencias: ver.ocorrencias, resultado: ver.resultado, evidencia: ver.evidencia,
            nova_acao: ver.resultado === 'INEFICAZ' ? ver.nova : null }
          if (await exec(() => api(`${Q}/capas/${sel}/verificacoes`, { body: corpo }), 'Verificação registrada.')) setVer(null)
        }}>Registrar</button></div>
      </Modal>}
    </>
  )
}
