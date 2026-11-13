import { estadoSinal, guardarInstantaneo, lerInstantaneo, registrarSwVisitas, rotuloSinal, semRede } from '../offline_sw' // claude-2 — V10 B2 (AUT-033)
import { guardarMedida, todasAsFilas, lerFila, reenviarComVersao, sincronizar, type RegistroFila } from '../offline_visitas' // claude-2 — V10 B2 (AUT-033)
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, baixar, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'
import { Amb, DIAS_SEMANA, type Ref, TabelaAlteracoes, TabelaDesvios, regularidade, useReferencias } from './engenharia'

const E = '/engenharia'
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

function useAcao(recarregar: () => void) {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const acao = async (rota: string, opts: { method?: string; body?: unknown; form?: FormData }, msg: string) => {
    try { setErro(''); setOk(''); const r = await api(rota, opts); setOk(msg); recarregar(); return r ?? true }
    catch (e: any) { setErro(e.message); return false }
  }
  return { erro, ok, acao, setErro }
}

const Avisos = ({ erro, ok }: { erro: string; ok: string }) => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}</>

// ---- início ---------------------------------------------------------------------------------------------------

export function InicioEngenharia() {
  const [p, setP] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${E}/painel`).then(setP).catch(e => setErro(e.message)) }, [])
  if (!p) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  return (
    <>
      <div className="topo"><h1>Engenharia Bontempo</h1><span className="muted">Seu papel: {rotuloCodigo(p.papel)}</span></div>
      <div className="cards">
        <Kpi rotulo="Contratos" valor={p.contratos} />
        <Kpi rotulo="Ambientes em revisão comercial" valor={p.ambientes_em_revisao} alerta={p.ambientes_em_revisao > 0} />
        <Kpi rotulo="Exceções aguardando gerência" valor={p.aguardando_gerente} alerta={p.aguardando_gerente > 0} />
        <Kpi rotulo="Aguardando confirmação" valor={p.aguardando_confirmacao} />
        <Kpi rotulo="Datas fora do calendário" valor={p.propostas_de_data} />
        <Kpi rotulo="Liberações pendentes" valor={p.liberacoes_pendentes} />
        <Kpi rotulo="Lotes de pasta pendentes" valor={p.lotes_pendentes} />
      </div>
      <div className="duas-colunas">
        <div className="card"><strong>Minhas visitas de hoje</strong><ListaVisitas lista={p.minhas_visitas_hoje} />
          <strong style={{ display: 'block', marginTop: 12 }}>Próximas</strong><ListaVisitas lista={p.minhas_proximas_visitas} /></div>
        <div className="card"><strong>Ambientes em revisão comercial</strong>
          {p.revisoes.length === 0 ? <div className="vazio">Nenhum.</div> : <ul>{p.revisoes.map((r: any, i: number) =>
            <li key={i}><Link to={`${E}/contratos/${r.contrato_id}`}>{r.ambiente}</Link> — {r.motivo}</li>)}</ul>}</div>
      </div>
    </>
  )
}

function ListaVisitas({ lista }: { lista: any[] }) {
  if (!lista.length) return <div className="vazio">Nenhuma.</div>
  return <ul>{lista.map(s => <li key={s.id}><Link to={`${E}/visitas/${s.id}`}>{s.numero}</Link> — {rotuloCodigo(s.etapa)} {dataBR(s.data_confirmada)} {s.hora_confirmada} · {s.cliente}</li>)}</ul>
}

// ---- agenda -------------------------------------------------------------------------------------------------------

export function AgendaEngenharia() {
  const [etapa, setEtapa] = useState<'VISTORIA' | 'MEDICAO'>('MEDICAO')
  const [mes, setMes] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1) })
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const dias = useMemo(() => {
    const ini = new Date(mes); ini.setDate(1 - ((mes.getDay() + 6) % 7))
    return Array.from({ length: 42 }, (_, i) => { const d = new Date(ini); d.setDate(ini.getDate() + i); return d })
  }, [mes])
  useEffect(() => {
    api<any[]>(`${E}/agenda?${new URLSearchParams({ etapa, inicio: iso(dias[0]), fim: iso(dias[41]) })}`).then(setLista).catch(e => setErro(e.message))
  }, [etapa, dias])
  const porDia = useMemo(() => {
    const m: Record<string, any[]> = {}
    for (const s of lista) (m[s.data_confirmada ?? s.data_desejada] ??= []).push(s)
    return m
  }, [lista])
  return (
    <>
      <div className="topo"><h1>Agenda de visitas</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="abas">
        <button className={etapa === 'VISTORIA' ? 'ativa' : ''} onClick={() => setEtapa('VISTORIA')}>Calendário de vistorias</button>
        <button className={etapa === 'MEDICAO' ? 'ativa' : ''} onClick={() => setEtapa('MEDICAO')}>Calendário de medições</button>
      </div>
      <div className="filtros">
        <button onClick={() => setMes(new Date(mes.getFullYear(), mes.getMonth() - 1, 1))}>‹ Anterior</button>
        <strong style={{ alignSelf: 'center' }}>{mes.toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' })}</strong>
        <button onClick={() => setMes(new Date(mes.getFullYear(), mes.getMonth() + 1, 1))}>Próximo ›</button>
        <span className="muted" style={{ alignSelf: 'center' }}>Pedidos ainda não confirmados aparecem na data desejada, em tracejado.</span>
      </div>
      <div className="calendario">
        {['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'].map(d => <div key={d} className="cal-cabecalho">{d}</div>)}
        {dias.map(d => { const k = iso(d); return (
          <div key={k} className={`cal-dia${d.getMonth() !== mes.getMonth() ? ' fora' : ''}${k === hoje() ? ' hoje' : ''}`}>
            <div className="cal-numero">{d.getDate()}<span className="cal-semana"> · {d.toLocaleDateString('pt-BR', { weekday: 'long' })}</span></div>
            {(porDia[k] ?? []).map(s => <Link key={s.id} to={`${E}/visitas/${s.id}`} className={`cal-evento ${s.estado}${s.data_confirmada ? '' : ' pedido'}`}
              title={`${s.numero} · ${s.cliente} · ${rotuloCodigo(s.estado)}${s.conferente ? ` · ${s.conferente}` : ''}`}>
              {s.hora_confirmada ?? s.hora_desejada} {s.cliente}</Link>)}
          </div>) })}
      </div>
    </>
  )
}

// ---- conferência (painel do líder) ------------------------------------------------------------------------------

export function ConferenciaEngenharia() {
  const [fila, setFila] = useState<any[]>([])
  const [ativas, setAtivas] = useState<any[]>([])
  const [dia, setDia] = useState(hoje(1))
  const [equipe, setEquipe] = useState<any[]>([])
  const [confirmando, setConfirmando] = useState<any>(null)
  const [reagendando, setReagendando] = useState<any>(null)
  const ref = useReferencias()
  const carregar = useCallback(() => {
    api<any[]>(`${E}/solicitacoes?estado=AGUARDANDO_LIDER`).then(setFila).catch(() => undefined)
    api<any[]>(`${E}/solicitacoes?estado=CONFIRMADA,REAGENDADA,EM_EXECUCAO`).then(setAtivas).catch(() => undefined)
  }, [])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { api(`${E}/equipe?dia=${dia}`).then((r: any) => setEquipe(r.equipe)).catch(() => undefined) }, [dia, fila, ativas])
  const { erro, ok, acao } = useAcao(carregar)
  return (
    <>
      <div className="topo"><h1>Conferência — painel do líder</h1></div>
      <Avisos erro={erro} ok={ok} />
      <h2>Aguardando confirmação ({fila.length})</h2>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Contrato</th><th>Cliente</th><th>Etapa</th><th>Tipo</th><th>Desejada</th><th>Ambientes</th><th></th></tr></thead>
        <tbody>{fila.map(s => <tr key={s.id}><td><Link to={`${E}/visitas/${s.id}`}>{s.numero}</Link></td>
          <td><Link to={`${E}/contratos/${s.contrato_id}`}>{s.contrato}</Link></td><td>{s.cliente}</td><td>{rotuloCodigo(s.etapa)}</td>
          <td>{rotuloCodigo(s.tipo)}</td><td>{dataBR(s.data_desejada)} {s.hora_desejada}</td>
          <td style={{ whiteSpace: 'normal' }}>{s.ambientes.map((a: any) => a.nome).join(', ')}</td>
          <td className="acoes"><button className="pequeno primario" onClick={() => setConfirmando({ ...s, data: s.data_desejada, hora: s.hora_desejada,
            conferente_id: ref?.conferentes[0]?.id ?? null, etapa_nova: s.etapa })}>Confirmar</button></td></tr>)}</tbody>
      </table>{fila.length === 0 && <div className="vazio">Nada aguardando.</div>}</div>

      <h2>Capacidade da equipe</h2>
      <div className="filtros"><label>Dia<input type="date" value={dia} onChange={e => setDia(e.target.value)} /></label></div>
      <div className="tabela"><table>
        <thead><tr><th>Conferente</th><th className="num">Medições</th><th className="num">Vistorias</th><th>Horários ocupados</th></tr></thead>
        <tbody>{equipe.map(m => <tr key={m.conferente_id}><td>{m.conferente}</td>
          <td className="num">{m.medicoes}/{m.capacidade_medicao}</td><td className="num">{m.vistorias}/{m.capacidade_vistoria}</td>
          <td>{m.horarios.join(', ') || '—'}</td></tr>)}</tbody>
      </table>{equipe.length === 0 && <div className="vazio">Nenhum conferente ativo (perfil Conferente no sistema Engenharia).</div>}</div>

      <h2>Visitas agendadas</h2>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Cliente</th><th>Etapa</th><th>Data</th><th>Conferente</th><th>Estado</th><th className="num">Remarcações</th><th></th></tr></thead>
        <tbody>{ativas.map(s => <tr key={s.id}><td><Link to={`${E}/visitas/${s.id}`}>{s.numero}</Link></td><td>{s.cliente}</td><td>{rotuloCodigo(s.etapa)}</td>
          <td>{dataBR(s.data_confirmada)} {s.hora_confirmada}</td><td>{s.conferente}</td><td><Situacao s={s.estado} /></td><td className="num">{s.reagendamentos}</td>
          <td className="acoes">{s.estado !== 'EM_EXECUCAO' && <button className="pequeno" onClick={() => setReagendando({ ...s, data: s.data_confirmada, hora: s.hora_confirmada,
            conferente_id: s.conferente_id, categoria: 'CLIENTE_INDISPONIVEL', motivo: '', etapa_nova: s.etapa })}>Reagendar</button>}</td></tr>)}</tbody>
      </table></div>

      {confirmando && ref && (
        <Modal titulo={`Confirmar ${confirmando.numero}`} onFechar={() => setConfirmando(null)}>
          <CamposAgenda f={confirmando} set={setConfirmando} ref_={ref} />
          <div className="botoes"><button className="primario" onClick={async () => {
            if (await acao(`${E}/solicitacoes/${confirmando.id}/confirmar`, { body: { data: confirmando.data, hora: confirmando.hora,
              conferente_id: confirmando.conferente_id, etapa: confirmando.etapa_nova, versao: confirmando.versao } }, 'Visita confirmada (ou enviada à gerência, se fora do calendário)')) setConfirmando(null) }}>Confirmar</button></div>
        </Modal>)}
      {reagendando && ref && (
        <Modal titulo={`Reagendar ${reagendando.numero}`} onFechar={() => setReagendando(null)}>
          <CamposAgenda f={reagendando} set={setReagendando} ref_={ref} />
          <div className="form">
            <label className="span2">Categoria<select value={reagendando.categoria} onChange={e => setReagendando({ ...reagendando, categoria: e.target.value })}>
              {Object.entries(ref.categorias_reagendamento).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
            <label className="span4">Motivo<textarea rows={2} value={reagendando.motivo} onChange={e => setReagendando({ ...reagendando, motivo: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={async () => {
            if (await acao(`${E}/solicitacoes/${reagendando.id}/reagendar`, { body: { categoria: reagendando.categoria, motivo: reagendando.motivo,
              data: reagendando.data, hora: reagendando.hora, conferente_id: reagendando.conferente_id, etapa: reagendando.etapa_nova,
              versao: reagendando.versao } }, 'Visita remarcada')) setReagendando(null) }}>Reagendar</button></div>
        </Modal>)}
    </>
  )
}

function CamposAgenda({ f, set, ref_ }: { f: any; set: (v: any) => void; ref_: Ref }) {
  return (
    <>
      <div className="form">
        <label className="span1">Data<input type="date" min={hoje()} value={f.data ?? ''} onChange={e => set({ ...f, data: e.target.value })} /></label>
        <label className="span1">Horário<input type="time" value={f.hora ?? ''} onChange={e => set({ ...f, hora: e.target.value })} /></label>
        <label className="span1">Conferente<select value={f.conferente_id ?? ''} onChange={e => set({ ...f, conferente_id: Number(e.target.value) })}>
          {ref_.conferentes.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
        <label className="span1">Natureza<select value={f.etapa_nova} onChange={e => set({ ...f, etapa_nova: e.target.value })}>
          <option value="VISTORIA">Vistoria</option><option value="MEDICAO">Medição</option></select></label>
      </div>
      <p className="muted">{regularidade(ref_, f.data)} Capacidade: {ref_.configuracao.capacidade_medicao} medições e {ref_.configuracao.capacidade_vistoria} vistorias
        por conferente por dia.{f.etapa_nova === 'MEDICAO' && f.etapa === 'VISTORIA' ? ' Sem vistoria aprovada, o checklist técnico é feito na própria medição.' : ''}</p>
    </>
  )
}

// ---- execução ---------------------------------------------------------------------------------------------------

export function MinhasVisitas() {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api<any[]>(`${E}/solicitacoes?minhas=true&estado=CONFIRMADA,REAGENDADA,EM_EXECUCAO,CONCLUIDA`).then(setLista).catch(() => undefined) }, [])
  return (
    <>
      <div className="topo"><h1>Minhas visitas</h1></div>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Cliente</th><th>Etapa</th><th>Data</th><th>Estado</th><th>Ambientes</th></tr></thead>
        <tbody>{lista.map(s => <tr key={s.id}><td><Link to={`${E}/visitas/${s.id}`}>{s.numero}</Link></td><td>{s.cliente}</td>
          <td>{rotuloCodigo(s.etapa)}</td><td>{dataBR(s.data_confirmada)} {s.hora_confirmada}</td><td><Situacao s={s.estado} /></td>
          <td>{s.ambientes.filter((a: any) => a.finalizado).length}/{s.ambientes.length} registrados</td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma visita designada a você.</div>}</div>
    </>
  )
}

export function VisitaEngenharia() {
  const { id } = useParams()
  const [s, setS] = useState<any>(null)
  const [amb, setAmb] = useState<number | null>(null)
  // claude-2 — V10 B2 (AUT-033): sem rede, abre a visita do instantâneo deste login; o service worker só guarda o casco do app
  const carregar = useCallback(() => {
    api(`${E}/solicitacoes/${id}`).then((v: any) => { guardarInstantaneo(`visita:${id}`, v); setS(v) })
      .catch(e => { if (semRede(e)) { const v = lerInstantaneo(`visita:${id}`); if (v) setS(v) } })
  }, [id])
  useEffect(() => { registrarSwVisitas() }, [])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, acao } = useAcao(carregar)
  if (!s) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const det = s.detalhes.find((d: any) => d.ambiente?.id === amb)
  return (
    <>
      <div className="topo"><h1>{s.numero} — {rotuloCodigo(s.etapa)} · {s.cliente}</h1><Situacao s={s.estado} /></div>
      <IndicadorSinal solicitacao={s.id} />
      <Avisos erro={erro} ok={ok} />
      <div className="card"><div className="grade-dados">
        <div><div className="rotulo">Contrato</div><Link to={`${E}/contratos/${s.contrato_id}`}>{s.contrato}</Link> {s.contrato_dados.numero_contrato ?? ''}</div>
        <div><div className="rotulo">Data</div>{s.data_confirmada ? `${dataBR(s.data_confirmada)} ${s.hora_confirmada}` : `desejada ${dataBR(s.data_desejada)} ${s.hora_desejada}`}</div>
        <div><div className="rotulo">Conferente</div>{s.conferente ?? '—'}</div><div><div className="rotulo">Consultor</div>{s.consultor}</div>
        <div><div className="rotulo">Projetista</div>{s.contrato_dados.projetista ?? '—'}</div>
        <div><div className="rotulo">Endereço</div>{s.contrato_dados.endereco_montagem ?? '—'}</div>
        <div><div className="rotulo">Responsável / contato</div>{s.contrato_dados.responsavel_obra ?? '—'} · {s.contrato_dados.contato_obra ?? '—'}</div>
        <div><div className="rotulo">Em obra</div>{s.contrato_dados.em_obra ? 'Sim' : 'Não'}</div>
        {s.etapa !== s.etapa_solicitada && <div><div className="rotulo">Natureza</div>pedida como {rotuloCodigo(s.etapa_solicitada).toLowerCase()}</div>}
        {s.justificativa && <div><div className="rotulo">Justificativa</div>{s.justificativa}</div>}
      </div></div>
      {['CONFIRMADA', 'REAGENDADA'].includes(s.estado) && <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <button className="primario" onClick={() => acao(`${E}/solicitacoes/${s.id}/iniciar`, { method: 'POST' }, 'Visita iniciada')}>Iniciar visita</button></div>}
      <h2>Ambientes</h2>
      <div className="chips">{s.detalhes.map((d: any) => d.ambiente && <button key={d.ambiente.id} className={`chip${amb === d.ambiente.id ? ' on' : ''}`}
        onClick={() => setAmb(d.ambiente.id)}>{d.ambiente.nome}{d.execucao?.finalizado_em ? ` ✓ ${rotuloCodigo(d.execucao.resultado)}` : d.execucao ? ' (rascunho)' : ''}</button>)}</div>
      {det && <RegistroAmbiente key={det.ambiente.id} s={s} det={det} acao={acao} />}
      {s.historico_reagendamentos.length > 0 && <><h2>Remarcações</h2><ul>{s.historico_reagendamentos.map((r: any) =>
        <li key={r.id}>{dataBR(r.de)} → {dataBR(r.para)} {r.hora} · {r.categoria}: {r.motivo} ({rotuloCodigo(r.situacao)})</li>)}</ul></>}
    </>
  )
}

// claude-2 — V10 pacote B2 (AUT-033): indicador "sem sinal / sincronizando / sincronizado" da visita; com rede, envia
// sozinho o que estiver na fila de qualquer ambiente da visita (o envio é idempotente, então repetir não duplica)
function IndicadorSinal({ solicitacao }: { solicitacao: number }) {
  const [online, setOnline] = useState(navigator.onLine)
  const [pend, setPend] = useState({ n: 0, conflito: 0 })
  const ocupado = useRef(false)
  const ciclo = useCallback(async () => {
    const regs = (await todasAsFilas().catch(() => [])).filter(r => r.solicitacao === solicitacao && r.medidas.length > 0)
    if (navigator.onLine && !ocupado.current) {
      ocupado.current = true
      try { for (const r of regs.filter(x => !x.conflito)) await sincronizar(r.solicitacao, r.ambiente) } finally { ocupado.current = false }
    }
    const rest = (await todasAsFilas().catch(() => [])).filter(r => r.solicitacao === solicitacao && r.medidas.length > 0)
    setPend({ n: rest.reduce((t, r) => t + r.medidas.length, 0), conflito: rest.filter(r => r.conflito).length })
  }, [solicitacao])
  useEffect(() => {
    const sobe = () => { setOnline(true); ciclo() }
    const cai = () => setOnline(false)
    window.addEventListener('online', sobe); window.addEventListener('offline', cai)
    ciclo()
    const t = window.setInterval(ciclo, 4000)
    return () => { window.removeEventListener('online', sobe); window.removeEventListener('offline', cai); window.clearInterval(t) }
  }, [ciclo])
  const est = estadoSinal(online, pend.n)
  const classe = est === 'SEM_SINAL' ? 'erro' : est === 'SINCRONIZANDO' ? 'aviso' : 'ok'
  return <div className={`${classe} sinal-visita`} role="status" aria-live="polite">
    <strong>{rotuloSinal[est]}</strong>
    {pend.n > 0 && ` — ${pend.n} medida(s) no aparelho${pend.conflito ? `, ${pend.conflito} ambiente(s) em conflito` : ''}`}
    {est === 'SEM_SINAL' && ' — você pode continuar medindo; o envio é automático quando a rede voltar.'}</div>
}

// claude-2 — V10 pacote B2 (AUT-033): medidas por parede/vão guardadas no aparelho e enviadas quando houver rede
function MedidasOffline({ s, a, versao, acao }: { s: any; a: any; versao: number; acao: any }) {
  const [reg, setReg] = useState<RegistroFila | undefined>()
  const [novo, setNovo] = useState({ parede: '', titulo: '', valor_mm: '' })
  const [msg, setMsg] = useState('')
  const [online, setOnline] = useState(navigator.onLine)
  const acaoRef = useRef(acao)
  acaoRef.current = acao
  const ler = useCallback(() => { lerFila(s.id, a.id).then(setReg).catch(() => undefined) }, [s.id, a.id])
  const enviar = useCallback(async () => {
    const r = await sincronizar(s.id, a.id)
    setMsg(r.resultado === 'ENVIADO' || r.resultado === 'DUPLICADO' ? 'Medidas enviadas.' : r.resultado === 'SEM_REDE' ? 'Sem rede: as medidas continuam guardadas no aparelho.'
      : r.resultado === 'CONFLITO' ? `Conflito: ${r.mensagem ?? 'a execução mudou no servidor'}` : r.resultado === 'ERRO' ? `Não enviou: ${r.mensagem}` : '')
    ler()
    if (r.resultado === 'ENVIADO' || r.resultado === 'DUPLICADO') acaoRef.current(`${E}/solicitacoes/${s.id}`, { method: 'GET' }, 'Medidas enviadas')
  }, [s.id, a.id, ler])
  useEffect(() => {
    ler()
    const sobe = () => { setOnline(true); enviar() }
    const cai = () => setOnline(false)
    window.addEventListener('online', sobe); window.addEventListener('offline', cai)
    return () => { window.removeEventListener('online', sobe); window.removeEventListener('offline', cai) }
  }, [ler, enviar])
  const guardar = async () => {
    if (!novo.titulo.trim() || novo.valor_mm === '' || Number(novo.valor_mm) < 0) { setMsg('Informe o título e o valor em mm.'); return }
    setReg(await guardarMedida(s.id, a.id, reg?.versao_base ?? versao, { parede: novo.parede || null, titulo: novo.titulo.trim().slice(0, 80), valor_mm: Number(novo.valor_mm) }))
    setNovo({ parede: '', titulo: '', valor_mm: '' })
    if (navigator.onLine) enviar(); else setMsg('Guardada no aparelho; será enviada quando voltar a rede.')
  }
  return (
    <div className="card">
      <h3>Medidas por parede ou vão {online ? '' : '(sem rede)'}</h3>
      <p className="muted">Ficam guardadas no aparelho e são enviadas sozinhas quando houver rede; reenviar não duplica.</p>
      <div className="filtros">
        <input placeholder="Parede ou vão (A, B, porta…)" maxLength={40} value={novo.parede} onChange={e => setNovo({ ...novo, parede: e.target.value })} />
        <input placeholder="Título" maxLength={80} value={novo.titulo} onChange={e => setNovo({ ...novo, titulo: e.target.value })} />
        <input type="number" min={0} placeholder="mm" value={novo.valor_mm} onChange={e => setNovo({ ...novo, valor_mm: e.target.value })} />
        <button className="pequeno primario" onClick={guardar}>Guardar medida</button>
      </div>
      {reg && reg.medidas.length > 0 && <>
        <p><strong>{reg.medidas.length}</strong> medida(s) aguardando envio{reg.conflito ? ' — em conflito' : ''}.</p>
        <div className="botoes" style={{ justifyContent: 'flex-start' }}>
          {reg.conflito
            ? <button className="pequeno" onClick={async () => { await reenviarComVersao(s.id, a.id, versao); await enviar() }}>Revisei: reenviar com a versão atual</button>
            : <button className="pequeno" onClick={enviar}>Enviar agora</button>}
        </div></>}
      {msg && <p className="muted">{msg}</p>}
    </div>
  )
}

function RegistroAmbiente({ s, det, acao }: { s: any; det: any; acao: any }) {
  const a = det.ambiente
  const e0 = det.execucao
  const [f, setF] = useState<any>(() => ({
    resultado: e0?.resultado ?? '', motivo_nao_realizado: e0?.motivo_nao_realizado ?? '', pendencias: e0?.pendencias ?? '',
    pendencia_impeditiva: e0?.pendencia_impeditiva ?? false, observacao: e0?.observacao ?? '', acesso_tipo: e0?.acesso_tipo ?? '',
    acesso_pavimento: e0?.acesso_pavimento ?? '', acesso_elevador: e0?.acesso_elevador ?? false, acesso_escada: e0?.acesso_escada ?? false,
    acesso_porta_largura_mm: e0?.acesso_porta_largura_mm ?? '', acesso_observacao: e0?.acesso_observacao ?? '',
    itens: s.checklist.map((i: any) => e0?.itens.find((x: any) => x.item_id === i.id) ?? { item_id: i.id, resposta: '', observacao: '', motivo_reprovacao: '' }),
    medidas: e0?.medidas?.length ? e0.medidas : [{ item_id: null, titulo: '', valor_mm: '' }] }))
  const finalizado = !!e0?.finalizado_em
  const bloq = finalizado || s.estado !== 'EM_EXECUCAO'
  const corpo = () => ({ ...f, versao: e0?.versao ?? null, resultado: f.resultado || null,
    acesso_porta_largura_mm: f.acesso_porta_largura_mm === '' ? null : Number(f.acesso_porta_largura_mm),
    itens: det.checklist_tecnico ? f.itens.filter((i: any) => i.resposta) : [],
    medidas: f.medidas.filter((m: any) => m.titulo && m.valor_mm !== '').map((m: any) => ({ ...m, valor_mm: Number(m.valor_mm) })) })
  const salvar = () => acao(`${E}/solicitacoes/${s.id}/ambientes/${a.id}`, { method: 'PUT', body: corpo() }, 'Rascunho salvo')
  const enviar = async (tipo: string, arquivo?: File, item?: number) => {
    if (!arquivo) return
    if (!e0) await salvar()
    const form = new FormData(); form.append('tipo', tipo); form.append('arquivo', arquivo)
    if (item) form.append('item_id', String(item))
    acao(`${E}/solicitacoes/${s.id}/ambientes/${a.id}/arquivos`, { form }, `${arquivo.name} anexado`)
  }
  const finalizar = async () => {
    const r = await acao(`${E}/solicitacoes/${s.id}/ambientes/${a.id}`, { method: 'PUT', body: corpo() }, 'Rascunho salvo')
    if (r) acao(`${E}/solicitacoes/${s.id}/ambientes/${a.id}/finalizar`, { body: { versao: (r as any).versao } }, `${a.nome} finalizado`)
  }
  const arquivos = (e0?.arquivos ?? []) as any[]
  return (
    <div className="card" style={{ marginTop: 12 }}>
      <strong>{a.nome}</strong> <Amb s={a.situacao} /> {finalizado && <span className="muted">finalizado — mudanças seguem pelas alterações de projeto</span>}
      {a.observacao && <p className="muted">Observação comercial: {a.observacao}</p>}
      {a.reaproveitamento && <p className="muted">Reaproveitamento: {a.reaproveitamento}</p>}
      {det.checklist_tecnico && <>
        <h3>Checklist técnico {s.etapa === 'MEDICAO' ? '(integrado à medição: o ambiente não tem vistoria aprovada)' : ''}</h3>
        <div className="tabela"><table><thead><tr><th>Requisito</th><th>Comercial</th><th>Técnico</th><th>Motivo (se Não)</th><th>Foto</th></tr></thead>
          <tbody>{f.itens.map((it: any, k: number) => {
            const descr = s.checklist.find((c: any) => c.id === it.item_id)?.descricao
            const com = a.respostas.find((r: any) => r.item_id === it.item_id)
            const fotos = arquivos.filter(x => x.tipo === 'FOTO' && x.item_id === it.item_id)
            return <tr key={it.item_id}><td style={{ whiteSpace: 'normal' }}>{descr}</td><td>{com?.resposta ?? '—'}</td>
              <td><select disabled={bloq} value={it.resposta ?? ''} onChange={e => setF({ ...f, itens: f.itens.map((x: any, j: number) => j === k ? { ...x, resposta: e.target.value } : x) })}>
                <option value="">—</option><option value="SIM">Sim</option><option value="NAO">Não</option></select></td>
              <td><input disabled={bloq} value={it.motivo_reprovacao ?? ''} onChange={e => setF({ ...f, itens: f.itens.map((x: any, j: number) => j === k ? { ...x, motivo_reprovacao: e.target.value } : x) })} /></td>
              <td>{fotos.length > 0 ? `${fotos.length} foto(s)` : ''}{!bloq && it.resposta === 'NAO' && <label className="botao pequeno">Foto<input type="file" hidden accept="image/*"
                onChange={e => { enviar('FOTO', e.target.files?.[0], it.item_id); e.target.value = '' }} /></label>}</td></tr>
          })}</tbody></table></div></>}
      <h3>Medidas (mm)</h3>
      {f.medidas.map((m: any, k: number) => (
        <div key={k} className="filtros">
          <input disabled={bloq} maxLength={80} placeholder="Título (ex.: parede da pia)" value={m.titulo} onChange={e => setF({ ...f, medidas: f.medidas.map((x: any, j: number) => j === k ? { ...x, titulo: e.target.value } : x) })} />
          <input disabled={bloq} type="number" min={0} placeholder="mm" value={m.valor_mm} onChange={e => setF({ ...f, medidas: f.medidas.map((x: any, j: number) => j === k ? { ...x, valor_mm: e.target.value } : x) })} />
          {!bloq && <button className="pequeno perigo" onClick={() => setF({ ...f, medidas: f.medidas.filter((_: any, j: number) => j !== k) })}>Remover</button>}
        </div>))}
      {!bloq && f.medidas.length < 30 && <button className="pequeno" onClick={() => setF({ ...f, medidas: [...f.medidas, { item_id: null, titulo: '', valor_mm: '' }] })}>Adicionar medida</button>}
      {!bloq && <MedidasOffline s={s} a={a} versao={e0?.versao ?? 1} acao={acao} />}
      <h3>Acesso ao imóvel</h3>
      <div className="form">
        <label className="span1">Tipo<select disabled={bloq} value={f.acesso_tipo} onChange={e => setF({ ...f, acesso_tipo: e.target.value })}>
          <option value="">—</option>{['CASA', 'APARTAMENTO', 'SALA_COMERCIAL', 'OUTRO'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
        <label className="span1">Pavimento<input disabled={bloq} value={f.acesso_pavimento} onChange={e => setF({ ...f, acesso_pavimento: e.target.value })} /></label>
        <label className="span1">Largura da porta (mm)<input disabled={bloq} type="number" value={f.acesso_porta_largura_mm} onChange={e => setF({ ...f, acesso_porta_largura_mm: e.target.value })} /></label>
        <label className="check span1"><input disabled={bloq} type="checkbox" checked={!!f.acesso_elevador} onChange={e => setF({ ...f, acesso_elevador: e.target.checked })} />Elevador</label>
        <label className="check span1"><input disabled={bloq} type="checkbox" checked={!!f.acesso_escada} onChange={e => setF({ ...f, acesso_escada: e.target.checked })} />Escada</label>
        <label className="span3">Observação do acesso<input disabled={bloq} value={f.acesso_observacao} onChange={e => setF({ ...f, acesso_observacao: e.target.value })} /></label>
      </div>
      <h3>Arquivos e evidências</h3>
      <ul>{arquivos.map(x => <li key={x.id}><button className="link" onClick={() => baixar(`${E}/arquivos/${x.id}`, { nome: x.nome })}>{x.nome}</button> ({rotuloCodigo(x.tipo)})
        {!bloq && <button className="pequeno perigo" onClick={() => acao(`${E}/arquivos/${x.id}`, { method: 'DELETE' }, 'Arquivo removido')}>Remover</button>}</li>)}</ul>
      {!bloq && <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <label className="botao pequeno">Arquivo de medidas<input type="file" hidden accept=".pdf,.dwg,.dxf,image/*" onChange={e => { enviar('MEDIDAS', e.target.files?.[0]); e.target.value = '' }} /></label>
        <label className="botao pequeno">Foto<input type="file" hidden accept="image/*" onChange={e => { enviar('FOTO', e.target.files?.[0]); e.target.value = '' }} /></label>
        <label className="botao pequeno">Vídeo (até 30 MB)<input type="file" hidden accept="video/*" onChange={e => { enviar('VIDEO', e.target.files?.[0]); e.target.value = '' }} /></label>
      </div>}
      <h3>Resultado</h3>
      <div className="form">
        <label className="span2">Resultado<select disabled={bloq} value={f.resultado} onChange={e => setF({ ...f, resultado: e.target.value })}>
          <option value="">—</option><option value="CONFORME">Conforme</option><option value="NAO_CONFORME">Não conforme (volta ao comercial)</option>
          <option value="PENDENTE">Pendente impeditivo (nova medição)</option><option value="NAO_REALIZADO">Não realizado</option></select></label>
        {f.resultado === 'NAO_REALIZADO' && <label className="span2">Por que não foi realizado<input disabled={bloq} value={f.motivo_nao_realizado} onChange={e => setF({ ...f, motivo_nao_realizado: e.target.value })} /></label>}
        <label className="span4">Pendências encontradas<textarea disabled={bloq} rows={2} value={f.pendencias} onChange={e => setF({ ...f, pendencias: e.target.value })} /></label>
        <label className="span4">Observações técnicas<textarea disabled={bloq} rows={2} value={f.observacao} onChange={e => setF({ ...f, observacao: e.target.value })} /></label>
      </div>
      {!bloq && <div className="botoes"><button onClick={salvar}>Salvar rascunho</button><button className="primario" onClick={finalizar}>Finalizar ambiente</button></div>}
    </div>
  )
}

// ---- aprovações gerenciais ----------------------------------------------------------------------------------------

export function AprovacoesEngenharia() {
  const [a, setA] = useState<any>(null)
  const [decidindo, setDecidindo] = useState<any>(null)
  const [parecer, setParecer] = useState('')
  const carregar = useCallback(() => { api(`${E}/aprovacoes`).then(setA).catch(() => undefined) }, [])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, acao } = useAcao(carregar)
  if (!a) return <div className="carregando">Carregando…</div>
  const decidir = async (aprovar: boolean) => {
    const d = decidindo
    const rota = d.kind === 'sol' ? `${E}/solicitacoes/${d.id}/decidir` : d.kind === 'prop' ? `${E}/propostas/${d.id}/decidir`
      : d.kind === 'lib' ? `${E}/liberacoes/${d.id}/decidir` : `${E}/passagens/${d.id}/decidir`
    if (await acao(rota, { body: { aprovar, parecer: parecer || null, versao: d.versao } }, aprovar ? 'Aprovado' : 'Recusado')) setDecidindo(null)
  }
  const Botao = ({ x, kind }: { x: any; kind: string }) => <button className="pequeno primario" onClick={() => { setDecidindo({ ...x, kind }); setParecer('') }}>Decidir</button>
  return (
    <>
      <div className="topo"><h1>Aprovações da gerência</h1></div>
      <Avisos erro={erro} ok={ok} />
      <h2>Exceções de visita ({a.solicitacoes.length})</h2>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Contrato</th><th>Etapa</th><th>Data</th><th>Exceções</th><th>Justificativa</th><th></th></tr></thead>
        <tbody>{a.solicitacoes.map((s: any) => <tr key={s.id}><td>{s.numero}</td><td><Link to={`${E}/contratos/${s.contrato_id}`}>{s.contrato}</Link></td>
          <td>{rotuloCodigo(s.etapa)}</td><td>{dataBR(s.data_desejada)} {s.hora_desejada}</td><td>{s.excecoes.join(', ')}</td>
          <td style={{ whiteSpace: 'normal' }}>{s.justificativa}</td><td className="acoes"><Botao x={s} kind="sol" /></td></tr>)}</tbody></table>
        {a.solicitacoes.length === 0 && <div className="vazio">Nenhuma.</div>}</div>
      <h2>Datas fora do calendário propostas pela conferência ({a.propostas.length})</h2>
      <div className="tabela"><table><thead><tr><th>Visita</th><th>De</th><th>Para</th><th>Conferente</th><th>Motivo</th><th></th></tr></thead>
        <tbody>{a.propostas.map((p: any) => <tr key={p.id}><td>{p.solicitacao.numero} · {p.solicitacao.cliente}</td><td>{dataBR(p.data_anterior) || '—'}</td>
          <td>{dataBR(p.nova_data)} {p.nova_hora}</td><td>{p.conferente}</td><td>{p.categoria}: {p.motivo}</td><td className="acoes"><Botao x={p} kind="prop" /></td></tr>)}</tbody></table>
        {a.propostas.length === 0 && <div className="vazio">Nenhuma.</div>}</div>
      <h2>Liberações antecipadas ({a.liberacoes.length})</h2>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Contrato</th><th>Aprovados</th><th>Pendentes</th><th>Justificativa</th><th></th></tr></thead>
        <tbody>{a.liberacoes.map((l: any) => <tr key={l.id}><td>{l.numero}</td><td><Link to={`${E}/contratos/${l.contrato_id}`}>{l.contrato}</Link></td>
          <td>{l.aprovados}</td><td>{l.pendentes}</td><td style={{ whiteSpace: 'normal' }}>{l.justificativa}</td><td className="acoes"><Botao x={l} kind="lib" /></td></tr>)}</tbody></table>
        {a.liberacoes.length === 0 && <div className="vazio">Nenhuma.</div>}</div>
      <h2>Lotes de passagem parcial ({a.lotes.length})</h2>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Contrato</th><th>Ambientes</th><th>Justificativa</th><th></th></tr></thead>
        <tbody>{a.lotes.map((p: any) => <tr key={p.id}><td>{p.numero}</td><td><Link to={`${E}/contratos/${p.contrato_id}`}>{p.contrato}</Link></td>
          <td>{p.ambientes.join(', ')}</td><td style={{ whiteSpace: 'normal' }}>{p.justificativa}</td><td className="acoes"><Botao x={p} kind="lote" /></td></tr>)}</tbody></table>
        {a.lotes.length === 0 && <div className="vazio">Nenhum.</div>}</div>
      {decidindo && (
        <Modal titulo={`Decidir ${decidindo.numero ?? decidindo.solicitacao?.numero}`} onFechar={() => setDecidindo(null)} estreito>
          {decidindo.kind === 'lib' && <p className="muted">Aprovar libera as próximas etapas; os ambientes pendentes continuam pendentes e os aptos ganham uma solicitação de medição.</p>}
          <div className="form"><label className="span4">Parecer (obrigatório para recusar, mínimo 10 caracteres)<textarea rows={3} value={parecer} onChange={e => setParecer(e.target.value)} /></label></div>
          <div className="botoes"><button className="perigo" onClick={() => decidir(false)}>Recusar</button><button className="primario" onClick={() => decidir(true)}>Aprovar</button></div>
        </Modal>)}
    </>
  )
}

// ---- alterações e desvios (visão geral) ----------------------------------------------------------------------------

export function AlteracoesEngenharia() {
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const ref = useReferencias()
  const carregar = useCallback(() => { api<any[]>(`${E}/alteracoes${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(() => undefined) }, [estado])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, acao } = useAcao(carregar)
  return (
    <>
      <div className="topo"><h1>Alterações de projeto</h1></div>
      <Avisos erro={erro} ok={ok} />
      <div className="filtros"><label>Situação<select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todas</option>
        {['REGISTRADA', 'EM_ANALISE', 'APLICADA', 'DESCARTADA'].map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label></div>
      <TabelaAlteracoes lista={lista} acao={acao} mostrarContrato podeMudar={!!ref && ['MASTER', 'GERENTE', 'LIDER'].includes(ref.papel)} />
    </>
  )
}

export function DesviosEngenharia() {
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('ABERTO')
  const carregar = useCallback(() => { api<any[]>(`${E}/desvios${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(() => undefined) }, [estado])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, acao } = useAcao(carregar)
  return (
    <>
      <div className="topo"><h1>Desvios de processo</h1></div>
      <Avisos erro={erro} ok={ok} />
      <p className="muted">Para registrar um desvio, abra o contrato → aba Desvios.</p>
      <div className="filtros"><label>Situação<select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todas</option>
        {['ABERTO', 'CONCLUIDO', 'CANCELADO'].map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label></div>
      <TabelaDesvios lista={lista} acao={acao} mostrarContrato />
    </>
  )
}

// ---- indicadores ----------------------------------------------------------------------------------------------------

const PAINEIS = ['Contratos e documentos', 'Ambientes', 'Produtividade', 'Projetistas', 'Alterações', 'Agenda', 'Desvios'] as const

export function IndicadoresEngenharia() {
  const [painel, setPainel] = useState<(typeof PAINEIS)[number]>('Contratos e documentos')
  const [f, setF] = useState({ periodo: '90d', inicio: '', fim: '', consultor_id: '', projetista_id: '', conferente_id: '', q: '' })
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  const ref = useReferencias()
  useEffect(() => {
    const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][])
    if (f.periodo === 'personalizado') qs.delete('periodo')
    api(`${E}/indicadores?${qs}`).then(setD).catch(e => setErro(e.message))
  }, [f])
  const Barras = ({ dados, campo = 'quantidade', rotulo = 'nome' }: { dados: any[]; campo?: string; rotulo?: string }) => {
    const max = Math.max(1, ...dados.map(x => Number(x[campo]) || 0))
    return <div className="barras">{dados.map((x, i) => <div key={i} className="barra-linha"><span className="barra-rotulo">{rotuloCodigo(String(x[rotulo]))}</span>
      <span className="barra"><i style={{ width: `${(100 * (Number(x[campo]) || 0)) / max}%` }} /></span><span className="barra-valor">{x[campo]}</span></div>)}
      {dados.length === 0 && <div className="vazio">Sem dados no período.</div>}</div>
  }
  return (
    <>
      <div className="topo"><h1>Indicadores da engenharia</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label>Período<select value={f.periodo} onChange={e => setF({ ...f, periodo: e.target.value })}>
          <option value="30d">30 dias</option><option value="90d">90 dias</option><option value="12m">12 meses</option><option value="tudo">Todo o histórico</option><option value="personalizado">Personalizado</option></select></label>
        {f.periodo === 'personalizado' && <><label>De<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
          <label>Até<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label></>}
        {ref && <><label>Consultor<select value={f.consultor_id} onChange={e => setF({ ...f, consultor_id: e.target.value })}><option value="">Todos</option>
          {ref.consultores.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
          <label>Projetista<select value={f.projetista_id} onChange={e => setF({ ...f, projetista_id: e.target.value })}><option value="">Todos</option>
            {ref.projetistas.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
          <label>Conferente<select value={f.conferente_id} onChange={e => setF({ ...f, conferente_id: e.target.value })}><option value="">Todos</option>
            {ref.conferentes.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label></>}
        <label>Contrato ou cliente<input value={f.q} onChange={e => setF({ ...f, q: e.target.value })} /></label>
      </div>
      <div className="abas">{PAINEIS.map(p => <button key={p} className={painel === p ? 'ativa' : ''} onClick={() => setPainel(p)}>{p}</button>)}</div>
      {d && painel === 'Contratos e documentos' && <>
        <div className="cards"><Kpi rotulo="Contratos" valor={d.contratos.total} /><Kpi rotulo="Documentação completa" valor={d.contratos.documentacao_completa} />
          <Kpi rotulo="Prontos para visita" valor={d.contratos.prontos_para_visita} /></div>
        <div className="duas-colunas"><div className="card"><strong>Por consultor</strong><Barras dados={d.contratos.por_consultor} /></div>
          <div className="card"><strong>Evolução mensal</strong><Barras dados={d.contratos.evolucao_mensal} campo="contratos" rotulo="mes" /></div></div>
        <div className="card"><strong>Documentação incompleta</strong><ul>{d.contratos.incompletos.map((c: any) =>
          <li key={c.id}><Link to={`${E}/contratos/${c.id}`}>{c.numero}</Link>: {c.faltam.join(', ')}</li>)}</ul></div></>}
      {d && painel === 'Ambientes' && <>
        <div className="cards"><Kpi rotulo="Ambientes" valor={d.ambientes.total} /><Kpi rotulo="Aptos" valor={d.ambientes.aptos} />
          <Kpi rotulo="Não aptos" valor={d.ambientes.nao_aptos} alerta /><Kpi rotulo="Em obra / sem obra" valor={`${d.ambientes.em_obra} / ${d.ambientes.sem_obra}`} />
          <Kpi rotulo="Valor total" valor={brl(d.ambientes.valor_total)} /><Kpi rotulo="Valor aprovado" valor={brl(d.ambientes.valor_aprovado)} /></div>
        <div className="duas-colunas"><div className="card"><strong>Por situação</strong><Barras dados={d.ambientes.por_situacao} /></div>
          <div className="card"><strong>Impedimentos mais comuns</strong><Barras dados={d.ambientes.impedimentos_mais_comuns} /></div></div></>}
      {d && painel === 'Produtividade' && <div className="tabela"><table>
        <thead><tr><th>Conferente</th><th className="num">Execuções</th><th className="num">Vistorias</th><th className="num">Medições</th><th className="num">Conformes</th><th className="num">Valor associado</th></tr></thead>
        <tbody>{d.produtividade.map((p: any) => <tr key={p.conferente}><td>{p.conferente}</td><td className="num">{p.execucoes}</td><td className="num">{p.vistorias}</td>
          <td className="num">{p.medicoes}</td><td className="num">{p.conformes}</td><td className="num">{brl(p.valor)}</td></tr>)}</tbody></table>
        {d.produtividade.length === 0 && <div className="vazio">Sem execuções no período.</div>}</div>}
      {d && painel === 'Projetistas' && <div className="tabela"><table>
        <thead><tr><th>Projetista</th><th className="num">Contratos</th><th className="num">Ambientes</th><th className="num">Alterações</th><th className="num">Erros de projeto</th></tr></thead>
        <tbody>{d.projetistas.map((p: any) => <tr key={p.projetista}><td>{p.projetista}</td><td className="num">{p.contratos}</td><td className="num">{p.ambientes}</td>
          <td className="num">{p.alteracoes}</td><td className="num">{p.erros_projeto}</td></tr>)}</tbody></table></div>}
      {d && painel === 'Alterações' && <>
        <div className="cards"><Kpi rotulo="Alterações" valor={d.alteracoes.total} /></div>
        <div className="duas-colunas"><div className="card"><strong>Por categoria</strong><Barras dados={d.alteracoes.por_categoria} /></div>
          <div className="card"><strong>Por responsabilidade</strong><Barras dados={d.alteracoes.por_responsabilidade} /></div>
          <div className="card"><strong>Por situação</strong><Barras dados={d.alteracoes.por_estado} /></div>
          <div className="card"><strong>Ambientes mais alterados</strong><Barras dados={d.alteracoes.ambientes_mais_alterados} /></div></div></>}
      {d && painel === 'Agenda' && <>
        <div className="cards"><Kpi rotulo="Solicitações" valor={d.agenda.solicitacoes} /><Kpi rotulo="Com exceção" valor={d.agenda.com_excecao} />
          <Kpi rotulo="Vistoria → medição" valor={d.agenda.convertidas_vistoria_medicao} /><Kpi rotulo="Reagendamentos" valor={d.agenda.reagendamentos} />
          <Kpi rotulo="Ambientes pendentes" valor={d.agenda.ambientes_pendentes} alerta /><Kpi rotulo="Não realizados" valor={d.agenda.ambientes_nao_realizados} alerta /></div>
        <div className="duas-colunas"><div className="card"><strong>Por situação</strong><Barras dados={d.agenda.por_estado} /></div>
          <div className="card"><strong>Reagendamentos por motivo</strong><Barras dados={d.agenda.reagendamentos_por_categoria} /></div></div></>}
      {d && painel === 'Desvios' && <>
        <div className="cards"><Kpi rotulo="Desvios" valor={d.desvios.total} /><Kpi rotulo="Média de dias antecipados" valor={d.desvios.media_dias_antecipados ?? '—'} />
          <Kpi rotulo="Cumprimento do prazo especial" valor={d.desvios.cumprimento_prazo_percentual != null ? `${d.desvios.cumprimento_prazo_percentual}%` : '—'} /></div>
        <div className="duas-colunas"><div className="card"><strong>Por tipo</strong><Barras dados={d.desvios.por_tipo} /></div>
          <div className="card"><strong>Por prioridade</strong><Barras dados={d.desvios.por_prioridade} /></div></div></>}
    </>
  )
}

// ---- cadastros, configurações e auditoria ---------------------------------------------------------------------------

export function CadastrosEngenharia() {
  const [itens, setItens] = useState<any[]>([])
  const [ref, setRef] = useState<Ref | null>(null)
  const [novoItem, setNovoItem] = useState({ contexto: 'EM_OBRA', descricao: '', ordem: 99 })
  const [novoEletro, setNovoEletro] = useState('')
  const [novoProj, setNovoProj] = useState({ nome: '', email: '' })
  const carregar = useCallback(() => {
    api<any[]>(`${E}/checklist-itens`).then(setItens).catch(() => undefined)
    api<Ref>(`${E}/referencias`).then(setRef).catch(() => undefined)
  }, [])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, acao } = useAcao(carregar)
  return (
    <>
      <div className="topo"><h1>Cadastros da engenharia</h1></div>
      <Avisos erro={erro} ok={ok} />
      <h2>Checklist comercial</h2>
      <p className="muted">Requisitos de contrato em obra e sem obra. Desativar não apaga respostas antigas.</p>
      <div className="tabela"><table><thead><tr><th>Contexto</th><th className="num">Ordem</th><th>Requisito</th><th>Ativo</th><th></th></tr></thead>
        <tbody>{itens.map(i => <tr key={i.id}><td>{rotuloCodigo(i.contexto)}</td><td className="num">{i.ordem}</td><td>{i.descricao}</td><td>{i.ativo ? 'Sim' : 'Não'}</td>
          <td className="acoes"><button className="pequeno" onClick={() => acao(`${E}/checklist-itens/${i.id}`, { method: 'PUT', body: { ...i, ativo: !i.ativo } }, 'Item atualizado')}>{i.ativo ? 'Desativar' : 'Ativar'}</button>
            <button className="pequeno" onClick={() => acao(`${E}/checklist-itens/${i.id}`, { method: 'PUT', body: { ...i, ordem: Math.max(1, i.ordem - 1) } }, 'Ordem ajustada')}>↑</button>
            <button className="pequeno" onClick={() => acao(`${E}/checklist-itens/${i.id}`, { method: 'PUT', body: { ...i, ordem: i.ordem + 1 } }, 'Ordem ajustada')}>↓</button></td></tr>)}</tbody></table></div>
      <div className="form">
        <label className="span1">Contexto<select value={novoItem.contexto} onChange={e => setNovoItem({ ...novoItem, contexto: e.target.value })}><option value="EM_OBRA">Em obra</option><option value="SEM_OBRA">Sem obra</option></select></label>
        <label className="span2">Novo requisito<input value={novoItem.descricao} onChange={e => setNovoItem({ ...novoItem, descricao: e.target.value })} /></label>
        <div className="span1" style={{ alignSelf: 'end' }}><button disabled={novoItem.descricao.trim().length < 3} onClick={async () => {
          if (await acao(`${E}/checklist-itens`, { body: novoItem }, 'Requisito criado')) setNovoItem({ ...novoItem, descricao: '' }) }}>Adicionar</button></div>
      </div>
      <div className="duas-colunas" style={{ marginTop: 16 }}>
        <div className="card"><strong>Projetistas</strong>
          <ul>{ref?.projetistas.map(p => <li key={p.id}>{p.nome} {p.email ? `(${p.email})` : ''} — {p.ativo ? 'ativo' : 'inativo'}
            <button className="pequeno" onClick={() => acao(`${E}/projetistas/${p.id}`, { method: 'PUT', body: { nome: p.nome, email: p.email, ativo: !p.ativo } }, 'Projetista atualizado')}>{p.ativo ? 'Inativar' : 'Ativar'}</button></li>)}</ul>
          <div className="filtros"><input placeholder="Nome" value={novoProj.nome} onChange={e => setNovoProj({ ...novoProj, nome: e.target.value })} />
            <input placeholder="E-mail" value={novoProj.email} onChange={e => setNovoProj({ ...novoProj, email: e.target.value })} />
            <button disabled={novoProj.nome.trim().length < 3} onClick={async () => { if (await acao(`${E}/projetistas`, { body: { ...novoProj, email: novoProj.email || null } }, 'Projetista criado')) setNovoProj({ nome: '', email: '' }) }}>Adicionar</button></div></div>
        <div className="card"><strong>Eletrodomésticos</strong>
          <div className="chips">{ref?.eletros.map(t => <button key={t.id} className={`chip${t.ativo ? ' on' : ''}`} title="Clique para ativar/inativar"
            onClick={() => acao(`${E}/eletros/${t.id}`, { method: 'PUT', body: { nome: t.nome, ativo: !t.ativo } }, 'Eletro atualizado')}>{t.nome}</button>)}</div>
          <div className="filtros"><input placeholder="Novo eletrodoméstico" value={novoEletro} onChange={e => setNovoEletro(e.target.value)} />
            <button disabled={novoEletro.trim().length < 2} onClick={async () => { if (await acao(`${E}/eletros`, { body: { nome: novoEletro } }, 'Eletro criado')) setNovoEletro('') }}>Adicionar</button></div></div>
      </div>
    </>
  )
}

export function ConfiguracaoEngenharia() {
  const [cfg, setCfg] = useState<any>(null)
  const ref = useReferencias()
  const carregar = useCallback(() => { api(`${E}/configuracao`).then(setCfg).catch(() => undefined) }, [])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, acao } = useAcao(carregar)
  if (!cfg || !ref) return <div className="carregando">Carregando…</div>
  const master = ref.papel === 'MASTER'
  const alterna = (lista: any[], v: any) => lista.includes(v) ? lista.filter(x => x !== v) : [...lista, v]
  return (
    <>
      <div className="topo"><h1>Configurações da agenda</h1></div>
      <Avisos erro={erro} ok={ok} />
      {!master && <div className="aviso">Somente o MASTER altera as configurações.</div>}
      <div className="card">
        <strong>Dias regulares de visita</strong>
        <div className="chips">{DIAS_SEMANA.map((d, i) => <button key={d} disabled={!master} className={`chip${cfg.dias_regulares.includes(i) ? ' on' : ''}`}
          onClick={() => setCfg({ ...cfg, dias_regulares: alterna(cfg.dias_regulares, i) })}>{d}</button>)}</div>
        <div className="form" style={{ marginTop: 12 }}>
          <label className="span1">Medições por conferente/dia<input disabled={!master} type="number" min={1} value={cfg.capacidade_medicao} onChange={e => setCfg({ ...cfg, capacidade_medicao: Number(e.target.value) })} /></label>
          <label className="span1">Vistorias por conferente/dia<input disabled={!master} type="number" min={1} value={cfg.capacidade_vistoria} onChange={e => setCfg({ ...cfg, capacidade_vistoria: Number(e.target.value) })} /></label>
          <label className="span1">Antecedência mínima (dias úteis)<input disabled={!master} type="number" min={0} value={cfg.antecedencia_dias_uteis} onChange={e => setCfg({ ...cfg, antecedencia_dias_uteis: Number(e.target.value) })} /></label>
          <label className="check span1"><input disabled={!master} type="checkbox" checked={cfg.emails_habilitados} onChange={e => setCfg({ ...cfg, emails_habilitados: e.target.checked })} />Avisos por e-mail</label>
        </div>
        <strong style={{ display: 'block', marginTop: 12 }}>Documentos exigidos para pedir visita</strong>
        <div className="chips">{Object.entries(ref.categorias_documento).map(([k, v]) => <button key={k} disabled={!master} className={`chip${cfg.documentos_visita.includes(k) ? ' on' : ''}`}
          onClick={() => setCfg({ ...cfg, documentos_visita: alterna(cfg.documentos_visita, k) })}>{v}</button>)}</div>
        {master && <div className="botoes"><button className="primario" onClick={() => acao(`${E}/configuracao`, { method: 'PUT', body: cfg }, 'Configurações salvas')}>Salvar</button></div>}
      </div>
    </>
  )
}

export function AuditoriaEngenharia() {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`${E}/auditoria`).then(setLista).catch(e => setErro(e.message)) }, [])
  return (
    <>
      <div className="topo"><h1>Auditoria da engenharia</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Quando</th><th>Contrato</th><th>Usuário</th><th>Perfil</th><th>Entidade</th><th>Ação</th><th>Detalhe</th></tr></thead>
        <tbody>{lista.map((e, i) => <tr key={i}><td>{new Date(e.data).toLocaleString('pt-BR')}</td><td>{e.contrato}</td><td>{e.usuario}</td><td>{rotuloCodigo(e.perfil ?? '')}</td>
          <td>{rotuloCodigo(e.entidade)} {e.entidade_id ?? ''}</td><td>{rotuloCodigo(e.acao)}</td><td style={{ whiteSpace: 'normal' }}>{e.detalhe ?? ''}</td></tr>)}</tbody></table></div>
    </>
  )
}
