// Manutenção e facilities (claude-2) — Atlas ERP-0269 a ERP-0278
import { useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { ProcedimentoVigente, VincularQr } from '../components/ProcedimentoVigente'
import { Abas, Eventos, Grade, Sel, Situacao, n, pedirMotivo, tentar, useCad, useLista } from './estoque_wms'
import { confirmar, pedirTexto } from '../components/Dialogo'

const PRIORIDADES = ['BAIXA', 'MEDIA', 'ALTA', 'EMERGENCIA']
const PERIODICIDADES = ['SEMANAL', 'QUINZENAL', 'MENSAL', 'BIMESTRAL', 'TRIMESTRAL', 'SEMESTRAL', 'ANUAL']
const DIAS_SEMANA = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb']
// tipo de evento do calendário na paleta da marca (texto branco sobre todas: contraste ≥ 4,5:1)
const CORES_CALENDARIO: Record<string, string> = { PREVENTIVA: 'var(--olive-texto)', OS: 'var(--info)', PARADA: 'var(--danger)', INSPECAO: 'var(--success)', GARANTIA: 'var(--warning)', CONTRATO: 'var(--muted)' }

const qs = (f: Record<string, string>) => new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString()
const dh = (s?: string | null) => (s ? `${dataBR(s)} ${String(s).slice(11, 16)}` : '')
const local = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
const agoraLocal = (horas = 0) => local(new Date(Date.now() + horas * 3600000))

function Lista({ rotulo, valor, onChange, opcoes, vazio = 'Todas' }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: string[]; vazio?: string }) {
  return <label>{rotulo}<select value={valor} onChange={e => onChange(e.target.value)}><option value="">{vazio}</option>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select></label>
}

function Opcoes({ valor, onChange, opcoes }: { valor: string; onChange: (v: string) => void; opcoes: string[] }) {
  return <select value={valor} onChange={e => onChange(e.target.value)}>{opcoes.map(o => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}</select>
}

function useEquipamentos() {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api('/manutencao/equipamentos?status=ATIVO,PARADO,EM_MANUTENCAO').then(setLista).catch(() => undefined) }, [])
  return lista
}

const rotEquip = (e: any) => `${e.codigo} - ${e.descricao}`

// ---- ERP-0269 Equipamentos -----------------------------------------------------------------------------------

export function Equipamentos() {
  const { pode } = useAuth()
  const cad = useCad()
  const [filtro, setFiltro] = useState({ status: '', criticidade: '', q: '' })
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/equipamentos?${qs(filtro)}`)
  const [bens, setBens] = useState<any[]>([])
  const [centros, setCentros] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  useEffect(() => { api('/contabil/centros-custo').then(setCentros).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/manutencao/equipamentos/${id}`).then(setSel).catch(e => setErro(e.message))
  const novo = () => { api('/manutencao/bens-disponiveis').then(setBens).catch(() => undefined); setForm({ codigo: '', descricao: '', tipo: 'EQUIPAMENTO', bem_id: '', unidade_fisica: '', localizacao: '', fabricante: '', modelo: '', numero_serie: '', garantia_fim: '', manual_tecnico: '', criticidade: 'B', centro_custo_id: '', responsavel_id: '', pecas: [] }) }
  const editar = () => { api('/manutencao/bens-disponiveis').then(b => setBens(sel.bem_id ? [{ id: sel.bem_id, plaqueta: sel.bem, descricao: '' }, ...b] : b)).catch(() => undefined); setForm({ ...sel, bem_id: sel.bem_id ?? '', centro_custo_id: sel.centro_custo_id ?? '', responsavel_id: sel.responsavel_id ?? '', garantia_fim: sel.garantia_fim ?? '', pecas: sel.pecas.map((p: any) => ({ produto_id: p.produto_id, quantidade_ideal: p.quantidade_ideal, lead_time_dias: p.lead_time_dias ?? '' })) }) }
  const txt = (v: any) => (v === '' ? null : v)
  const salvar = () => tentar(() => api(form.id ? `/manutencao/equipamentos/${form.id}` : '/manutencao/equipamentos', { method: form.id ? 'PUT' : 'POST', body: {
    codigo: form.codigo, descricao: txt(form.descricao), tipo: form.tipo, bem_id: n(form.bem_id), unidade_fisica: txt(form.unidade_fisica), localizacao: txt(form.localizacao),
    fabricante: txt(form.fabricante), modelo: txt(form.modelo), numero_serie: txt(form.numero_serie), garantia_fim: txt(form.garantia_fim), manual_tecnico: txt(form.manual_tecnico),
    criticidade: form.criticidade, centro_custo_id: n(form.centro_custo_id), responsavel_id: n(form.responsavel_id),
    pecas: form.pecas.map((p: any) => ({ produto_id: Number(p.produto_id), quantidade_ideal: Number(p.quantidade_ideal || 0), lead_time_dias: n(p.lead_time_dias) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const set = (c: string) => (e: any) => setForm({ ...form, [c]: e.target.value })
  return (
    <>
      <div className="topo"><h1>Cadastro de equipamentos</h1>{pode('MAN_EQUIPAMENTOS', 'incluir') && <button className="primario" onClick={novo}>Novo equipamento</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ATIVO', 'EM_MANUTENCAO', 'PARADO', 'INATIVO']} />
        <Lista rotulo="Criticidade" valor={filtro.criticidade} onChange={v => setFiltro({ ...filtro, criticidade: v })} opcoes={['A', 'B', 'C']} />
        <label>Busca<input value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} /></label></div>
      <p className="muted">O equipamento pode ser um bem do patrimônio: descrição, localização, centro de custo e série vêm do bem, e a OS em execução põe o bem em manutenção. Criticidade A exige fabricante, modelo e manual técnico.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th>Bem</th><th>Unidade</th><th>Localização</th><th>Crit.</th><th>Próxima preventiva</th><th>OS abertas</th><th>Garantia</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel?.id === e.id ? ' selecionada' : ''}`} onClick={() => abrir(e.id)}><td>{e.codigo}</td><td>{e.descricao}</td><td>{e.bem ?? ''}</td><td>{e.unidade_fisica ?? ''}</td><td>{e.localizacao}</td><td>{e.criticidade}</td>
          <td>{dataBR(e.proxima_preventiva)}{e.preventiva_vencida && <span className="alerta"> vencida</span>}</td><td className="num">{e.os_abertas}</td><td>{e.garantia && <Situacao s={e.garantia} />}</td><td><Situacao s={e.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum equipamento.</div>}</div>
      {sel && <>
        <h2>{sel.codigo} · {sel.descricao}{sel.bem && ` · bem ${sel.bem}`}</h2>
        <ProcedimentoVigente entidade="EQUIPAMENTO" entidadeId={sel.id} />
        <div className="botoes"><VincularQr entidade="EQUIPAMENTO" entidadeId={sel.id} rotulo="QR do equipamento" />
          {sel.status !== 'INATIVO' && pode('MAN_EQUIPAMENTOS', 'alterar') && <button onClick={editar}>Alterar</button>}
          {sel.status !== 'INATIVO' && pode('MAN_EQUIPAMENTOS', 'inativar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo da inativação'); if (m) tentar(() => api(`/manutencao/equipamentos/${sel.id}/inativar`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Inativar</button>}
          {sel.status === 'INATIVO' && pode('MAN_EQUIPAMENTOS', 'inativar') && <button onClick={() => tentar(() => api(`/manutencao/equipamentos/${sel.id}/reativar`, { body: {} }), setErro, r => { setSel(r); carregar() })}>Reativar</button>}
        </div>
        <p className="muted">{sel.fabricante && `${sel.fabricante} ${sel.modelo ?? ''} · `}{sel.numero_serie && `série ${sel.numero_serie} · `}{sel.garantia_fim && `garantia até ${dataBR(sel.garantia_fim)} · `}{sel.responsavel && `responsável ${sel.responsavel} · `}{sel.parada_aberta && `parada ${sel.parada_aberta} em aberto`}</p>
        <h2>Peças compatíveis</h2>
        <div className="tabela"><table><thead><tr><th>SKU</th><th className="num">Quantidade ideal</th><th className="num">Lead time (dias)</th></tr></thead>
          <tbody>{sel.pecas.map((p: any) => <tr key={p.id}><td>{p.produto}</td><td className="num">{num(p.quantidade_ideal, 2)}</td><td className="num">{p.lead_time_dias ?? ''}</td></tr>)}</tbody></table>
          {sel.pecas.length === 0 && <div className="vazio">Sem peças compatíveis.</div>}</div>
        <h2>Ordens recentes</h2>
        <div className="tabela"><table><thead><tr><th>OS</th><th>Tipo</th><th>Início previsto</th><th className="num">Custo</th><th>Situação</th></tr></thead>
          <tbody>{sel.ordens.map((o: any) => <tr key={o.id}><td>{o.numero}</td><td>{o.tipo}</td><td>{dh(o.inicio_previsto)}</td><td className="num">{brl(o.custo_total)}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Equipamento ${form.codigo}` : 'Novo equipamento'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label>Código *<input value={form.codigo} onChange={set('codigo')} /></label>
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['EQUIPAMENTO', 'INSTALACAO']} /></label>
          <label className="span2">Bem patrimonial<Sel itens={bens} value={form.bem_id} vazio="(sem bem)" rotulo={b => `${b.plaqueta}${b.descricao ? ' - ' + b.descricao : ''}`} onChange={v => setForm({ ...form, bem_id: v })} /></label>
          <label className="span4">Descrição<textarea rows={2} placeholder="vazio: a do bem" value={form.descricao ?? ''} onChange={set('descricao')} /></label>
          <label className="span2">Unidade física<input value={form.unidade_fisica ?? ''} onChange={set('unidade_fisica')} /></label>
          <label className="span2">Localização<input placeholder="vazio: a do bem" value={form.localizacao ?? ''} onChange={set('localizacao')} /></label>
          <label>Fabricante<input value={form.fabricante ?? ''} onChange={set('fabricante')} /></label>
          <label>Modelo<input value={form.modelo ?? ''} onChange={set('modelo')} /></label>
          <label>Número de série<input value={form.numero_serie ?? ''} onChange={set('numero_serie')} /></label>
          <label>Fim da garantia<input type="date" value={form.garantia_fim ?? ''} onChange={set('garantia_fim')} /></label>
          <label className="span2">Manual técnico<input value={form.manual_tecnico ?? ''} onChange={set('manual_tecnico')} /></label>
          <label>Criticidade<Opcoes valor={form.criticidade} onChange={v => setForm({ ...form, criticidade: v })} opcoes={['A', 'B', 'C']} /></label>
        </div>}
        <h3 className="secao-form">Valores e contexto</h3>{<div className="form">
          <label className="span2">Centro de custo<Sel itens={centros} value={form.centro_custo_id} vazio="(o do bem)" rotulo={c => `${c.codigo} - ${c.descricao}`} onChange={v => setForm({ ...form, centro_custo_id: v })} /></label>
          <label className="span2">Responsável<Sel itens={cad.usuarios} value={form.responsavel_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, responsavel_id: v })} /></label>
        </div>}
        <h3 className="secao-form">Peças compatíveis</h3>{<Grade cad={cad} linhas={form.pecas} setLinhas={l => setForm({ ...form, pecas: l })} nova={{ produto_id: '', quantidade_ideal: '', lead_time_dias: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'SKU', tipo: 'produto' }, { campo: 'quantidade_ideal', rotulo: 'Quantidade ideal', tipo: 'numero' }, { campo: 'lead_time_dias', rotulo: 'Lead time (dias)', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Calendário (padrão de tela calendário) ---------------------------------------------------------------------

export function CalendarioManutencao({ equipamentoId = '' }: { equipamentoId?: string }) {
  const [mes, setMes] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1) })
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [dia, setDia] = useState<string | null>(null)
  const iso = (x: Date) => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`
  const inicioGrade = new Date(mes.getFullYear(), mes.getMonth(), 1 - mes.getDay())
  const dias = Array.from({ length: 42 }, (_, i) => new Date(inicioGrade.getFullYear(), inicioGrade.getMonth(), inicioGrade.getDate() + i))
  useEffect(() => {
    api(`/manutencao/calendario?${qs({ inicio: iso(dias[0]), fim: iso(dias[41]), equipamento_id: equipamentoId })}`).then(setD).catch(e => setErro(e.message))
  }, [mes, equipamentoId]) // eslint-disable-line react-hooks/exhaustive-deps
  const porDia: Record<string, any[]> = {}
  for (const ev of d?.eventos ?? []) (porDia[ev.data] ??= []).push(ev)
  const hojeIso = hoje()
  const titulo = mes.toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' })
  return (
    <>
      <div className="botoes"><button onClick={() => setMes(new Date(mes.getFullYear(), mes.getMonth() - 1, 1))}>‹ Mês anterior</button>
        <strong style={{ alignSelf: 'center', minWidth: 160, textAlign: 'center', textTransform: 'capitalize' }}>{titulo}</strong>
        <button onClick={() => setMes(new Date(mes.getFullYear(), mes.getMonth() + 1, 1))}>Próximo mês ›</button>
        <button onClick={() => { const x = new Date(); setMes(new Date(x.getFullYear(), x.getMonth(), 1)) }}>Hoje</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', margin: '6px 0' }}>{Object.entries(CORES_CALENDARIO).map(([t, c]) => <span key={t} className="muted"><span style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 2, background: c, marginRight: 4 }} />{t.toLowerCase()}{d?.resumo?.[t] ? ` (${d.resumo[t]})` : ''}</span>)}</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))', gap: 4 }}>
        {DIAS_SEMANA.map(x => <div key={x} className="muted" style={{ textAlign: 'center', fontSize: 12 }}>{x}</div>)}
        {dias.map(x => {
          const k = iso(x), evs = porDia[k] ?? [], fora = x.getMonth() !== mes.getMonth()
          return <div key={k} className="card clicavel" onClick={() => setDia(k)} style={{ minHeight: 86, padding: 6, opacity: fora ? 0.5 : 1, outline: k === hojeIso ? '2px solid var(--olive)' : dia === k ? '2px solid var(--borda-campo)' : undefined }}>
            <div style={{ fontSize: 12, fontWeight: 600 }}>{x.getDate()}</div>
            {evs.slice(0, 3).map((ev, i) => <div key={i} title={`${ev.titulo} · ${ev.equipamento}`} style={{ fontSize: 11, color: '#fff', background: CORES_CALENDARIO[ev.tipo] ?? 'var(--muted)', borderRadius: 3, padding: '1px 4px', marginTop: 2, overflow: 'hidden', whiteSpace: 'nowrap', textOverflow: 'ellipsis', textDecoration: ['VENCIDA', 'ATRASADA'].includes(ev.status) ? 'underline wavy' : undefined }}>{ev.titulo}</div>)}
            {evs.length > 3 && <div className="muted" style={{ fontSize: 11 }}>+{evs.length - 3}</div>}
          </div>
        })}
      </div>
      {dia && <><h2>{dataBR(dia)}</h2>
        <div className="tabela"><table><thead><tr><th>Tipo</th><th>Compromisso</th><th>Equipamento / local</th><th>Situação</th></tr></thead>
          <tbody>{(porDia[dia] ?? []).map((ev, i) => <tr key={i}><td>{ev.tipo}</td><td><a href={ev.rota}>{ev.titulo}</a></td><td>{ev.equipamento}</td><td><Situacao s={ev.status} /></td></tr>)}</tbody></table>
          {!(porDia[dia] ?? []).length && <div className="vazio">Nada programado.</div>}</div></>}
    </>
  )
}

// ---- ERP-0270 Planos preventivos -------------------------------------------------------------------------------

export function PlanosPreventivos() {
  const { pode } = useAuth()
  const equipamentos = useEquipamentos()
  const [visao, setVisao] = useState('cal')
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/planos${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aviso, setAviso] = useState('')
  const abrir = (id: number) => api(`/manutencao/planos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any = {}) => tentar(() => api(`/manutencao/planos/${sel.id}/${caminho}`, { body }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/manutencao/planos/${form.id}` : '/manutencao/planos', { method: form.id ? 'PUT' : 'POST', body: {
    equipamento_id: Number(form.equipamento_id), descricao: form.descricao, periodicidade: form.periodicidade, proxima_execucao: form.proxima_execucao, tempo_padrao_horas: Number(form.tempo_padrao_horas),
    tecnico_equipe: form.tecnico_equipe, prioridade: form.prioridade, checklist: form.checklist, materiais_estimados: form.materiais_estimados || null,
    tarefas: form.tarefas.map((t: any) => ({ etapa: Number(t.etapa), descricao: t.descricao, tempo_horas: Number(t.tempo_horas), criterio_aceite: t.criterio_aceite })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const gerar = () => tentar(() => api('/manutencao/planos/gerar', { body: {} }), setErro, (r: any[]) => { setAviso(`${r.length} OS preventiva(s) gerada(s)${r.length ? ': ' + r.map(o => o.numero).join(', ') : ''}`); carregar() })
  const tempoTarefas = (form?.tarefas ?? []).reduce((s: number, t: any) => s + Number(t.tempo_horas || 0), 0)
  const set = (c: string) => (e: any) => setForm({ ...form, [c]: e.target.value })
  return (
    <>
      <div className="topo"><h1>Planos preventivos</h1><div className="botoes">
        {pode('MAN_PLANOS', 'gerar') && <button onClick={gerar}>Gerar OS preventivas</button>}
        {pode('MAN_PLANOS', 'incluir') && <button className="primario" onClick={() => { setForm({ equipamento_id: '', descricao: '', periodicidade: 'MENSAL', proxima_execucao: hoje(7), tempo_padrao_horas: 1, tecnico_equipe: '', prioridade: 'MEDIA', checklist: '', materiais_estimados: '', tarefas: [{ etapa: 1, descricao: '', tempo_horas: 1, criterio_aceite: '' }] }) }}>Novo plano</button>}</div></div>
      <Abas abas={[['cal', 'Calendário'], ['lista', 'Planos']]} ativa={visao} onTrocar={setVisao} />
      {aviso && <div className="aviso">{aviso}</div>}
      {erro && !form && <div className="erro">{erro}</div>}
      {visao === 'cal' ? <CalendarioManutencao /> : <>
        <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RASCUNHO', 'ATIVO', 'SUSPENSO', 'ENCERRADO']} vazio="Todos" /></div>
        <p className="muted">O plano ativo gera a OS preventiva até a antecedência do parâmetro (rotina diária ou botão acima) e avança a próxima execução pela periodicidade. A soma dos tempos das tarefas é o tempo padrão.</p>
        <div className="tabela"><table><thead><tr><th>Nº</th><th>Equipamento</th><th>Plano</th><th>Periodicidade</th><th>Próxima</th><th>Última</th><th className="num">Tempo (h)</th><th>Equipe</th><th>Situação</th></tr></thead>
          <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${sel?.id === p.id ? ' selecionada' : ''}`} onClick={() => abrir(p.id)}><td>{p.numero}</td><td>{p.equipamento}</td><td>{p.descricao}</td><td>{p.periodicidade}</td>
            <td>{dataBR(p.proxima_execucao)}{p.vencido && <span className="alerta"> vencida</span>}</td><td>{dataBR(p.ultima_execucao)}</td><td className="num">{num(p.tempo_padrao_horas, 2)}</td><td>{p.tecnico_equipe}</td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
          {lista.length === 0 && <div className="vazio">Nenhum plano.</div>}</div>
        {sel && <>
          <h2>Plano {sel.numero} · {sel.descricao} · {sel.equipamento}</h2>
          <div className="botoes">
            {['RASCUNHO', 'SUSPENSO'].includes(sel.status) && pode('MAN_PLANOS', 'alterar') && <button onClick={() => { setForm({ ...sel, materiais_estimados: sel.materiais_estimados ?? '' }) }}>Alterar</button>}
            {['RASCUNHO', 'SUSPENSO'].includes(sel.status) && pode('MAN_PLANOS', 'ativar') && <button className="primario" onClick={async () => (await confirmar('Ativar o plano?')) && acao('ativar')}>Ativar</button>}
            {sel.status === 'ATIVO' && pode('MAN_PLANOS', 'gerar') && <button onClick={() => tentar(() => api('/manutencao/planos/gerar', { body: { plano_id: sel.id } }), setErro, () => abrir(sel.id))}>Gerar OS agora</button>}
            {sel.status !== 'ENCERRADO' && pode('MAN_PLANOS', 'alterar') && <button onClick={async () => { const d = await pedirTexto('Nova data (AAAA-MM-DD)', sel.proxima_execucao); const m = d && (await pedirMotivo('Motivo da reprogramação')); if (d && m) acao('reprogramar', { data: d, motivo: m }) }}>Reprogramar</button>}
            {sel.status === 'ATIVO' && pode('MAN_PLANOS', 'suspender') && <button onClick={async () => { const m = await pedirMotivo('Motivo da suspensão'); if (m) acao('suspender', { motivo: m }) }}>Suspender</button>}
            {sel.status !== 'ENCERRADO' && pode('MAN_PLANOS', 'encerrar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do encerramento'); if (m) acao('encerrar', { motivo: m }) }}>Encerrar</button>}
          </div>
          <p className="muted">Próximas execuções: {sel.proximas.map(dataBR).join(', ')} · checklist: {sel.checklist}{sel.materiais_estimados && ` · materiais: ${sel.materiais_estimados}`}</p>
          <div className="tabela"><table><thead><tr><th>Etapa</th><th>Tarefa</th><th className="num">Tempo (h)</th><th>Critério de aceite</th></tr></thead>
            <tbody>{sel.tarefas.map((t: any) => <tr key={t.id}><td>{t.etapa}</td><td>{t.descricao}</td><td className="num">{num(t.tempo_horas, 2)}</td><td>{t.criterio_aceite}</td></tr>)}</tbody></table></div>
          <div className="tabela"><table><thead><tr><th>OS gerada</th><th>Início previsto</th><th>Situação</th></tr></thead>
            <tbody>{sel.ordens.map((o: any) => <tr key={o.id}><td>{o.numero}</td><td>{dh(o.inicio_previsto)}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table></div>
          <Eventos eventos={sel.eventos} />
        </>}
      </>}
      {form && <Modal largo titulo={form.id ? `Plano ${form.numero}` : 'Novo plano preventivo'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Equipamento *<Sel itens={equipamentos} value={form.equipamento_id} rotulo={rotEquip} onChange={v => setForm({ ...form, equipamento_id: v })} /></label>
          <label className="span2">Plano *<input value={form.descricao} onChange={set('descricao')} /></label>
          <label>Periodicidade<Opcoes valor={form.periodicidade} onChange={v => setForm({ ...form, periodicidade: v })} opcoes={PERIODICIDADES} /></label>
          <label>Próxima execução *<input type="date" value={form.proxima_execucao} onChange={set('proxima_execucao')} /></label>
          <label>Tempo padrão (h) *<input type="number" step="0.25" value={form.tempo_padrao_horas} onChange={set('tempo_padrao_horas')} /></label>
          <label>Prioridade<Opcoes valor={form.prioridade} onChange={v => setForm({ ...form, prioridade: v })} opcoes={PRIORIDADES} /></label>
          <label className="span2">Técnico/equipe *<input value={form.tecnico_equipe} onChange={set('tecnico_equipe')} /></label>
          <label className="span4">Checklist *<textarea rows={2} value={form.checklist} onChange={set('checklist')} /></label>
          <label className="span4">Materiais estimados<textarea rows={2} placeholder="obrigatório quando o equipamento tem peças compatíveis" value={form.materiais_estimados} onChange={set('materiais_estimados')} /></label>
        </div>}<h3 className="secao-form">Tarefas ({tempoTarefas} h)</h3>{<Grade cad={useCadVazio} linhas={form.tarefas} setLinhas={l => setForm({ ...form, tarefas: l })} nova={{ etapa: form.tarefas.length + 1, descricao: '', tempo_horas: 1, criterio_aceite: '' }}
          colunas={[{ campo: 'etapa', rotulo: 'Etapa', tipo: 'numero' }, { campo: 'descricao', rotulo: 'Tarefa' }, { campo: 'tempo_horas', rotulo: 'Tempo (h)', tipo: 'numero' }, { campo: 'criterio_aceite', rotulo: 'Critério de aceite' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

const useCadVazio = { produtos: [], locais: [], parceiros: [], usuarios: [], contas: [], rotProduto: () => '', rotLocal: () => '', rotConta: () => '', nomeUsuario: () => '' } as unknown as ReturnType<typeof useCad>

// ---- ERP-0271 Solicitação de manutenção ---------------------------------------------------------------------------

export function SolicitacoesManutencao() {
  const { pode } = useAuth()
  const equipamentos = useEquipamentos()
  const [filtro, setFiltro] = useState({ status: '', prioridade: '' })
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/solicitacoes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [os, setOs] = useState<any>(null)
  const abrir = (id: number) => api(`/manutencao/solicitacoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any = {}) => tentar(() => api(`/manutencao/solicitacoes/${sel.id}/${caminho}`, { body }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/manutencao/solicitacoes/${form.id}` : '/manutencao/solicitacoes', { method: form.id ? 'PUT' : 'POST', body: {
    solicitante: form.solicitante || null, local: form.local, equipamento_id: Number(form.equipamento_id), descricao_defeito: form.descricao_defeito, impacto_operacao: form.impacto_operacao,
    prioridade: form.prioridade, prazo_desejado: form.prazo_desejado, evidencias: form.evidencias } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const set = (c: string) => (e: any) => setForm({ ...form, [c]: e.target.value })
  return (
    <>
      <div className="topo"><h1>Solicitação de manutenção</h1>{pode('MAN_SOLICITACOES', 'incluir') && <button className="primario" onClick={() => { setForm({ solicitante: '', local: '', equipamento_id: '', descricao_defeito: '', impacto_operacao: 'PARCIAL', prioridade: 'MEDIA', prazo_desejado: hoje(3), evidencias: [] }) }}>Nova solicitação</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ABERTA', 'APROVADA', 'ATENDIDA', 'REJEITADA', 'CANCELADA']} />
        <Lista rotulo="Prioridade" valor={filtro.prioridade} onChange={v => setFiltro({ ...filtro, prioridade: v })} opcoes={PRIORIDADES} /></div>
      <p className="muted">Equipamento parado exige foto; emergência exige impacto na operação. Aprovar a solicitação de equipamento parado registra a parada, que se encerra na conclusão da OS.</p>
      {erro && !form && !os && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Abertura</th><th>Solicitante</th><th>Equipamento</th><th>Defeito</th><th>Impacto</th><th>Prioridade</th><th>Prazo</th><th>OS</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(s => <tr key={s.id} className={`clicavel${sel?.id === s.id ? ' selecionada' : ''}`} onClick={() => abrir(s.id)}><td>{s.numero}</td><td>{dh(s.data_abertura)}</td><td>{s.solicitante}</td><td>{s.equipamento}</td><td>{s.descricao_defeito.slice(0, 60)}</td>
          <td>{s.impacto_operacao.replace(/_/g, ' ')}</td><td>{s.prioridade}</td><td>{dataBR(s.prazo_desejado)}{s.atrasada && <span className="alerta"> atrasada</span>}</td><td>{s.ordem_numero ?? ''}</td><td><Situacao s={s.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma solicitação.</div>}</div>
      {sel && <>
        <h2>Solicitação {sel.numero} · {sel.equipamento}</h2>
        <div className="botoes">
          {sel.status === 'ABERTA' && pode('MAN_SOLICITACOES', 'alterar') && <button onClick={() => { setForm({ ...sel }) }}>Alterar</button>}
          {sel.status === 'ABERTA' && pode('MAN_SOLICITACOES', 'aprovar') && <button className="primario" onClick={async () => (await confirmar('Aprovar a solicitação?')) && acao('aprovar')}>Aprovar</button>}
          {sel.status === 'ABERTA' && pode('MAN_SOLICITACOES', 'rejeitar') && <button onClick={async () => { const m = await pedirMotivo('Motivo da rejeição'); if (m) acao('rejeitar', { motivo: m }) }}>Rejeitar</button>}
          {sel.status === 'APROVADA' && !sel.ordem_id && pode('MAN_ORDENS', 'incluir') && <button className="primario" onClick={() => setOs({ equipe_designada: '', inicio_previsto: agoraLocal(1), fim_previsto: agoraLocal(5), tipo: 'CORRETIVA', custo_estimado: '' })}>Gerar OS</button>}
          {['ABERTA', 'APROVADA'].includes(sel.status) && !sel.ordem_id && pode('MAN_SOLICITACOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p>{sel.descricao_defeito}</p>
        <p className="muted">Local {sel.local} · solicitante {sel.solicitante}{sel.ordem_numero && ` · OS ${sel.ordem_numero}`}{sel.parada_id && ' · parada registrada'}{sel.motivo && ` · ${sel.motivo}`}</p>
        <div className="tabela"><table><thead><tr><th>Arquivo</th><th>Categoria</th><th>Data</th></tr></thead>
          <tbody>{sel.evidencias.map((x: any) => <tr key={x.id}><td>{x.arquivo}</td><td>{x.categoria}</td><td>{dataBR(x.data)}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Solicitação ${form.numero}` : 'Nova solicitação'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Solicitante<input placeholder="vazio: o seu nome" value={form.solicitante ?? ''} onChange={set('solicitante')} /></label>
          <label className="span2">Local *<input value={form.local} onChange={set('local')} /></label>
          <label className="span2">Equipamento *<Sel itens={equipamentos} value={form.equipamento_id} rotulo={rotEquip} onChange={v => setForm({ ...form, equipamento_id: v })} /></label>
          <label>Impacto<Opcoes valor={form.impacto_operacao} onChange={v => setForm({ ...form, impacto_operacao: v })} opcoes={['SEM_IMPACTO', 'PARCIAL', 'PARADO']} /></label>
          <label>Prioridade<Opcoes valor={form.prioridade} onChange={v => setForm({ ...form, prioridade: v })} opcoes={PRIORIDADES} /></label>
          <label>Prazo desejado *<input type="date" value={form.prazo_desejado} onChange={set('prazo_desejado')} /></label>
          <label className="span4">Descrição do defeito *<textarea rows={3} value={form.descricao_defeito} onChange={set('descricao_defeito')} /></label>
        </div>}<h3 className="secao-form">Arquivos e evidências</h3>{<Grade cad={useCadVazio} linhas={form.evidencias} setLinhas={l => setForm({ ...form, evidencias: l })} nova={{ arquivo: '', categoria: 'FOTO', data: hoje() }}
          colunas={[{ campo: 'arquivo', rotulo: 'Arquivo' }, { campo: 'categoria', rotulo: 'Categoria', opcoes: ['FOTO', 'VIDEO', 'DOCUMENTO'] }, { campo: 'data', rotulo: 'Data', tipo: 'data' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
      {os && <Modal estreito titulo={`OS da solicitação ${sel.numero}`} onFechar={() => setOs(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Tipo<Opcoes valor={os.tipo} onChange={v => setOs({ ...os, tipo: v })} opcoes={['CORRETIVA', 'PREDITIVA']} /></label>
          <label className="span2">Equipe designada *<input value={os.equipe_designada} onChange={e => setOs({ ...os, equipe_designada: e.target.value })} /></label>
          <label className="span2">Início previsto<input type="datetime-local" value={os.inicio_previsto} onChange={e => setOs({ ...os, inicio_previsto: e.target.value })} /></label>
          <label className="span2">Fim previsto<input type="datetime-local" value={os.fim_previsto} onChange={e => setOs({ ...os, fim_previsto: e.target.value })} /></label>
          <label className="span2">Custo estimado<input type="number" step="0.01" value={os.custo_estimado} onChange={e => setOs({ ...os, custo_estimado: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setOs(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/manutencao/solicitacoes/${sel.id}/gerar-ordem`, { body: { ...os, custo_estimado: n(os.custo_estimado) } }), setErro, () => { setOs(null); abrir(sel.id); carregar() })}>Gerar OS</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0272 Ordem de manutenção -----------------------------------------------------------------------------------

function FichaOrdem({ o }: { o: any }) {
  return <>
    <p>{o.descricao_servico}</p>
    <p className="muted">Equipe {o.equipe_designada} · {dh(o.inicio_previsto)} a {dh(o.fim_previsto)} · {num(o.horas_previstas, 2)} h previstas{o.custo_estimado != null && ` · estimado ${brl(o.custo_estimado)}`}{o.contrato_numero && ` · contrato ${o.contrato_numero}`}{o.fornecedor && ` · terceiro ${o.fornecedor} ${brl(o.valor_terceiros)}`}{o.solicitacao_numero && ` · solicitação ${o.solicitacao_numero}`}{o.plano_numero && ` · plano ${o.plano_numero}`}</p>
    {o.status === 'CONCLUIDA' && <div className="cards">
      <div className="card kpi"><div className="rotulo">Peças</div><div className="valor">{brl(o.custo_pecas)}</div></div>
      <div className="card kpi"><div className="rotulo">Mão de obra</div><div className="valor">{brl(o.custo_mao_obra)}</div></div>
      <div className="card kpi"><div className="rotulo">Terceiros</div><div className="valor">{brl(o.valor_terceiros)}</div></div>
      <div className="card kpi"><div className="rotulo">Custo total</div><div className="valor">{brl(o.custo_total)}</div></div></div>}
    <h2>Operações</h2>
    <div className="tabela"><table><thead><tr><th>Atividade</th><th>Técnico</th><th className="num">Horas</th><th>Situação</th></tr></thead>
      <tbody>{o.operacoes.map((x: any) => <tr key={x.id}><td>{x.atividade}</td><td>{x.tecnico}</td><td className="num">{num(x.horas, 2)}</td><td><Situacao s={x.status} /></td></tr>)}</tbody></table></div>
    {o.pecas.length > 0 && <><h2>Peças previstas</h2><div className="tabela"><table><thead><tr><th>Produto</th><th>Local</th><th className="num">Quantidade</th><th>Reserva</th></tr></thead>
      <tbody>{o.pecas.map((x: any) => <tr key={x.id}><td>{x.produto}</td><td>{x.local}</td><td className="num">{num(x.quantidade, 2)}</td><td>{x.reserva_id ? `#${x.reserva_id}` : '—'}</td></tr>)}</tbody></table></div></>}
  </>
}

export function OrdensManutencao() {
  const { pode } = useAuth()
  const cad = useCad()
  const equipamentos = useEquipamentos()
  const [filtro, setFiltro] = useState({ status: '', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/ordens?${qs(filtro)}`)
  const [contratos, setContratos] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  useEffect(() => { api('/manutencao/contratos?status=VIGENTE').then(setContratos).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/manutencao/ordens/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any = {}) => tentar(() => api(`/manutencao/ordens/${sel.id}/${caminho}`, { body }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/manutencao/ordens/${form.id}` : '/manutencao/ordens', { method: form.id ? 'PUT' : 'POST', body: {
    tipo: form.tipo, equipamento_id: Number(form.equipamento_id), solicitacao_id: n(form.solicitacao_id), descricao_servico: form.descricao_servico, equipe_designada: form.equipe_designada, prioridade: form.prioridade,
    inicio_previsto: form.inicio_previsto, fim_previsto: form.fim_previsto, custo_estimado: n(form.custo_estimado), contrato_id: n(form.contrato_id), fornecedor_id: n(form.fornecedor_id),
    valor_terceiros: Number(form.valor_terceiros || 0), vencimento_terceiros: form.vencimento_terceiros || null, documento_terceiros: form.documento_terceiros || null,
    operacoes: form.operacoes.map((x: any) => ({ atividade: x.atividade, tecnico: x.tecnico, horas: Number(x.horas) })),
    pecas: form.pecas.map((x: any) => ({ produto_id: Number(x.produto_id), local_id: Number(x.local_id), quantidade: Number(x.quantidade) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const set = (c: string) => (e: any) => setForm({ ...form, [c]: e.target.value })
  const fornecedores = cad.parceiros.filter(p => p.eh_fornecedor)
  return (
    <>
      <div className="topo"><h1>Ordem de manutenção</h1>{pode('MAN_ORDENS', 'incluir') && <button className="primario" onClick={() => { setForm({ tipo: 'CORRETIVA', equipamento_id: '', solicitacao_id: '', descricao_servico: '', equipe_designada: '', prioridade: 'MEDIA', inicio_previsto: agoraLocal(1), fim_previsto: agoraLocal(5), custo_estimado: '', contrato_id: '', fornecedor_id: '', valor_terceiros: 0, vencimento_terceiros: '', documento_terceiros: '', operacoes: [{ atividade: '', tecnico: '', horas: 1 }], pecas: [] }) }}>Nova OS</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['ABERTA', 'PLANEJADA', 'EM_EXECUCAO', 'CONCLUIDA', 'CANCELADA']} />
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['PREVENTIVA', 'CORRETIVA', 'PREDITIVA']} vazio="Todos" /></div>
      <p className="muted">Liberar a OS reserva as peças previstas no estoque. A execução (check-in, consumo e conclusão) fica em Execução da OS. Serviço de terceiro gera o título a pagar na conclusão; OS de contrato é paga na medição do contrato.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>OS</th><th>Tipo</th><th>Origem</th><th>Equipamento</th><th>Equipe</th><th>Prioridade</th><th>Início previsto</th><th className="num">Horas</th><th className="num">Custo</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className={`clicavel${sel?.id === o.id ? ' selecionada' : ''}`} onClick={() => abrir(o.id)}><td>{o.numero}</td><td>{o.tipo}</td><td>{o.origem}</td><td>{o.equipamento}</td><td>{o.equipe_designada}</td><td>{o.prioridade}</td>
          <td>{dh(o.inicio_previsto)}{o.atrasada && <span className="alerta"> atrasada</span>}</td><td className="num">{num(o.horas_previstas, 2)}</td><td className="num">{brl(o.status === 'CONCLUIDA' ? o.custo_total : o.custo_estimado)}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma OS.</div>}</div>
      {sel && <>
        <ProcedimentoVigente entidade="OS_MANUTENCAO" entidadeId={sel.id} />
        <h2>OS {sel.numero} · {sel.equipamento} <Situacao s={sel.status} /></h2>
        <div className="botoes">
          {sel.status === 'ABERTA' && pode('MAN_ORDENS', 'alterar') && <button onClick={() => { setForm({ ...sel, inicio_previsto: String(sel.inicio_previsto).slice(0, 16), fim_previsto: String(sel.fim_previsto).slice(0, 16), solicitacao_id: sel.solicitacao_id ?? '', custo_estimado: sel.custo_estimado ?? '', contrato_id: sel.contrato_id ?? '', fornecedor_id: sel.fornecedor_id ?? '', vencimento_terceiros: sel.vencimento_terceiros ?? '', documento_terceiros: sel.documento_terceiros ?? '', pecas: sel.pecas.map((x: any) => ({ produto_id: x.produto_id, local_id: x.local_id, quantidade: x.quantidade })) }) }}>Alterar</button>}
          {sel.status === 'ABERTA' && pode('MAN_ORDENS', 'liberar') && <button className="primario" onClick={async () => (await confirmar('Liberar a OS e reservar as peças?')) && acao('liberar')}>Liberar</button>}
          {['ABERTA', 'PLANEJADA', 'EM_EXECUCAO'].includes(sel.status) && pode('MAN_ORDENS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <FichaOrdem o={sel} />
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `OS ${form.numero}` : 'Nova ordem de manutenção'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['PREVENTIVA', 'CORRETIVA', 'PREDITIVA']} /></label>
          <label className="span2">Equipamento *<Sel itens={equipamentos} value={form.equipamento_id} rotulo={rotEquip} onChange={v => setForm({ ...form, equipamento_id: v })} /></label>
          <label>Prioridade<Opcoes valor={form.prioridade} onChange={v => setForm({ ...form, prioridade: v })} opcoes={PRIORIDADES} /></label>
          <label className="span4">Descrição do serviço *<textarea rows={3} value={form.descricao_servico} onChange={set('descricao_servico')} /></label>
          <label className="span2">Equipe designada *<input value={form.equipe_designada} onChange={set('equipe_designada')} /></label>
          <label>Início previsto<input type="datetime-local" value={form.inicio_previsto} onChange={set('inicio_previsto')} /></label>
          <label>Fim previsto<input type="datetime-local" value={form.fim_previsto} onChange={set('fim_previsto')} /></label>
        </div>}
        <h3 className="secao-form">Valores e cálculos</h3>{<div className="form">
          <label>Custo estimado<input type="number" step="0.01" placeholder="obrigatório com terceiro ou contrato" value={form.custo_estimado} onChange={set('custo_estimado')} /></label>
          <label className="span3">Contrato de manutenção<Sel itens={contratos} value={form.contrato_id} vazio="(nenhum)" rotulo={c => `${c.numero} · ${c.prestador}`} onChange={v => setForm({ ...form, contrato_id: v })} /></label>
          <label className="span2">Terceiro avulso<Sel itens={fornecedores} value={form.fornecedor_id} vazio="(nenhum)" rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label>Valor do terceiro<input type="number" step="0.01" value={form.valor_terceiros} onChange={set('valor_terceiros')} /></label>
          <label>Vencimento<input type="date" value={form.vencimento_terceiros} onChange={set('vencimento_terceiros')} /></label>
          <label className="span2">Documento do terceiro<input value={form.documento_terceiros} onChange={set('documento_terceiros')} /></label>
        </div>}
        <h3 className="secao-form">Operações</h3>{<Grade cad={cad} linhas={form.operacoes} setLinhas={l => setForm({ ...form, operacoes: l })} nova={{ atividade: '', tecnico: '', horas: 1 }}
          colunas={[{ campo: 'atividade', rotulo: 'Atividade' }, { campo: 'tecnico', rotulo: 'Técnico' }, { campo: 'horas', rotulo: 'Horas', tipo: 'numero' }]} />}
        <h3 className="secao-form">Peças previstas</h3>{<Grade cad={cad} linhas={form.pecas} setLinhas={l => setForm({ ...form, pecas: l })} nova={{ produto_id: '', local_id: '', quantidade: 1 }}
          colunas={[{ campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'local_id', rotulo: 'Local', itens: cad.locais, rotulo_item: cad.rotLocal }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0273 Execução da OS -------------------------------------------------------------------------------------

export function ExecucaoOS() {
  const { pode } = useAuth()
  const cad = useCad()
  const { lista, carregar, erro, setErro } = useLista('/manutencao/execucao')
  const [lotes, setLotes] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [ap, setAp] = useState<any>(null)
  const [conc, setConc] = useState<any>(null)
  useEffect(() => { api('/estoque/lotes').then(setLotes).catch(() => undefined) }, [])
  const abrir = (id: number) => api(`/manutencao/ordens/${id}`).then(setSel).catch(e => setErro(e.message))
  const depois = (r: any) => { setSel(r); carregar() }
  const apontar = () => tentar(() => api(`/manutencao/ordens/${sel.id}/apontamentos`, { body: {
    tecnico: ap.tecnico, check_in: ap.check_in, check_out: ap.check_out, diagnostico: ap.diagnostico, servico_executado: ap.servico_executado, pecas_utilizadas: ap.pecas_utilizadas || null,
    horas_trabalhadas: n(ap.horas_trabalhadas), evidencia_foto: ap.evidencia_foto || null,
    consumos: ap.consumos.map((c: any) => ({ produto_id: Number(c.produto_id), lote_id: n(c.lote_id), quantidade: Number(c.quantidade), local_id: Number(c.local_id) })) } }), setErro, r => { setAp(null); depois(r) })
  return (
    <>
      <div className="topo"><h1>Execução da OS</h1></div>
      <p className="muted">Fila do técnico: OS liberadas e em execução. Iniciar põe o equipamento (e o bem patrimonial) em manutenção; o apontamento baixa as peças no estoque (consumindo a reserva da OS) e lança a despesa; a conclusão apura o custo real e devolve o equipamento à operação.</p>
      {erro && !ap && !conc && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>OS</th><th>Tipo</th><th>Equipamento</th><th>Equipe</th><th>Início previsto</th><th>Prioridade</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className={`clicavel${sel?.id === o.id ? ' selecionada' : ''}`} onClick={() => abrir(o.id)}><td>{o.numero}</td><td>{o.tipo}</td><td>{o.equipamento}</td><td>{o.equipe_designada}</td><td>{dh(o.inicio_previsto)}{o.atrasada && <span className="alerta"> atrasada</span>}</td><td>{o.prioridade}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma OS liberada.</div>}</div>
      {sel && <>
        <ProcedimentoVigente entidade="OS_MANUTENCAO" entidadeId={sel.id} />
        <h2>OS {sel.numero} · {sel.equipamento} <Situacao s={sel.status} />{sel.iniciada_em && ` · iniciada ${dh(sel.iniciada_em)}`}</h2>
        <div className="botoes">
          {sel.status === 'PLANEJADA' && pode('MAN_EXECUCAO', 'executar') && <button className="primario" onClick={async () => (await confirmar('Iniciar a execução (check-in)?')) && tentar(() => api(`/manutencao/ordens/${sel.id}/iniciar`, { body: {} }), setErro, depois)}>Iniciar</button>}
          {sel.status === 'EM_EXECUCAO' && pode('MAN_EXECUCAO', 'executar') && <button className="primario" onClick={() => { setAp({ tecnico: sel.operacoes[0]?.tecnico ?? '', check_in: String(sel.iniciada_em).slice(0, 16), check_out: agoraLocal(), diagnostico: '', servico_executado: '', pecas_utilizadas: '', horas_trabalhadas: '', evidencia_foto: '', consumos: sel.pecas.map((x: any) => ({ produto_id: x.produto_id, lote_id: '', quantidade: x.quantidade, local_id: x.local_id })) }) }}>Apontar</button>}
          {sel.status === 'EM_EXECUCAO' && pode('MAN_ORDENS', 'concluir') && <button onClick={() => setConc({ resultado: '', operacoes: sel.operacoes.map((x: any) => ({ id: x.id, atividade: x.atividade, status: x.status === 'PENDENTE' ? 'CONCLUIDA' : x.status, observacao: x.observacao ?? '' })) })}>Concluir OS</button>}
        </div>
        <FichaOrdem o={sel} />
        <h2>Apontamentos</h2>
        <div className="tabela"><table><thead><tr><th>Técnico</th><th>Check-in</th><th>Check-out</th><th className="num">Horas</th><th>Diagnóstico</th><th>Serviço</th><th>Peças</th><th className="num">Valor</th><th>Situação</th><th /></tr></thead>
          <tbody>{(sel.apontamentos ?? []).map((a: any) => <tr key={a.id}><td>{a.tecnico}</td><td>{dh(a.check_in)}</td><td>{dh(a.check_out)}</td><td className="num">{num(a.horas_trabalhadas, 2)}</td><td>{a.diagnostico}</td><td>{a.servico_executado}</td><td>{a.pecas_utilizadas ?? ''}</td><td className="num">{brl(a.valor_pecas)}</td><td><Situacao s={a.status} /></td>
            <td>{a.status === 'REGISTRADO' && sel.status === 'EM_EXECUCAO' && pode('MAN_EXECUCAO', 'estornar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno'); if (m) tentar(() => api(`/manutencao/ordens/${sel.id}/apontamentos/${a.id}/estornar`, { body: { motivo: m } }), setErro, depois) }}>Estornar</button>}</td></tr>)}</tbody></table>
          {!(sel.apontamentos ?? []).length && <div className="vazio">Sem apontamentos.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {ap && <Modal largo titulo={`Apontamento da OS ${sel.numero}`} onFechar={() => setAp(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Técnico *<input value={ap.tecnico} onChange={e => setAp({ ...ap, tecnico: e.target.value })} /></label>
          <label>Check-in<input type="datetime-local" value={ap.check_in} onChange={e => setAp({ ...ap, check_in: e.target.value })} /></label>
          <label>Check-out<input type="datetime-local" value={ap.check_out} onChange={e => setAp({ ...ap, check_out: e.target.value })} /></label>
          <label>Horas trabalhadas<input type="number" step="0.25" placeholder="vazio: check-out − check-in" value={ap.horas_trabalhadas} onChange={e => setAp({ ...ap, horas_trabalhadas: e.target.value })} /></label>
          <label className="span3">Serviço executado *<input value={ap.servico_executado} onChange={e => setAp({ ...ap, servico_executado: e.target.value })} /></label>
          <label className="span4">Diagnóstico *<textarea rows={3} value={ap.diagnostico} onChange={e => setAp({ ...ap, diagnostico: e.target.value })} /></label>
          <label className="span4">Peças utilizadas<input placeholder="vazio: montado pelos consumos" value={ap.pecas_utilizadas} onChange={e => setAp({ ...ap, pecas_utilizadas: e.target.value })} /></label>
        </div>}
        <h3 className="secao-form">Arquivos e evidências</h3>{<div className="form"><label className="span4">Evidência (foto)<input placeholder="obrigatória para equipamento crítico (A)" value={ap.evidencia_foto} onChange={e => setAp({ ...ap, evidencia_foto: e.target.value })} /></label></div>}
        <h3 className="secao-form">Consumos</h3>{<Grade cad={cad} lotes={lotes} linhas={ap.consumos} setLinhas={l => setAp({ ...ap, consumos: l })} nova={{ produto_id: '', lote_id: '', quantidade: 1, local_id: '' }}
          colunas={[{ campo: 'produto_id', rotulo: 'Produto', tipo: 'produto' }, { campo: 'lote_id', rotulo: 'Lote', tipo: 'lote' }, { campo: 'quantidade', rotulo: 'Quantidade', tipo: 'numero' }, { campo: 'local_id', rotulo: 'Depósito', itens: cad.locais, rotulo_item: cad.rotLocal }]} />}
        <div className="botoes"><button onClick={() => setAp(null)}>Cancelar</button><button className="primario" onClick={apontar}>Registrar</button></div>
      </Modal>}
      {conc && <Modal largo titulo={`Concluir a OS ${sel.numero}`} onFechar={() => setConc(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="tabela"><table><thead><tr><th>Operação</th><th>Resultado</th><th>Observação</th></tr></thead>
          <tbody>{conc.operacoes.map((x: any, i: number) => <tr key={x.id}><td>{x.atividade}</td>
            <td><Opcoes valor={x.status} onChange={v => setConc({ ...conc, operacoes: conc.operacoes.map((y: any, j: number) => (j === i ? { ...y, status: v } : y)) })} opcoes={['CONCLUIDA', 'CANCELADA', 'PENDENTE']} /></td>
            <td><input value={x.observacao} onChange={e => setConc({ ...conc, operacoes: conc.operacoes.map((y: any, j: number) => (j === i ? { ...y, observacao: e.target.value } : y)) })} /></td></tr>)}</tbody></table></div>
        <div className="form"><label className="span4">Resultado *<textarea rows={3} value={conc.resultado} onChange={e => setConc({ ...conc, resultado: e.target.value })} /></label></div>
        <div className="form"><label className="check span4"><input type="checkbox" checked={!!conc.teste_funcional_ok} onChange={e => setConc({ ...conc, teste_funcional_ok: e.target.checked })} />Teste funcional aprovado (obrigatório para liberar o equipamento)</label>
          <label className="span4">Inspeção final *<textarea rows={2} value={conc.inspecao_final ?? ''} onChange={e => setConc({ ...conc, inspecao_final: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={() => setConc(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/manutencao/ordens/${sel.id}/concluir`, { body: { resultado: conc.resultado, teste_funcional_ok: !!conc.teste_funcional_ok, inspecao_final: conc.inspecao_final || null, operacoes: conc.operacoes.map((x: any) => ({ id: x.id, status: x.status, observacao: x.observacao || null })) } }), setErro, r => { setConc(null); depois(r) })}>Concluir</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0274 Paradas de equipamento --------------------------------------------------------------------------------

export function ParadasEquipamento() {
  const { pode } = useAuth()
  const cad = useCad()
  const equipamentos = useEquipamentos()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/paradas${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/manutencao/paradas/${id}`).then(setSel).catch(e => setErro(e.message))
  const salvar = () => tentar(() => api(form.id ? `/manutencao/paradas/${form.id}` : '/manutencao/paradas', { method: form.id ? 'PUT' : 'POST', body: {
    equipamento_id: Number(form.equipamento_id), tipo: form.tipo, inicio: form.inicio, fim: form.fim || null, causa_provavel: form.causa_provavel, impacto_servico: form.impacto_servico,
    producao_perdida: n(form.producao_perdida), responsavel_id: n(form.responsavel_id), ordem_id: n(form.ordem_id),
    eventos: form.eventos.map((x: any) => ({ data: x.data, descricao: x.descricao, tempo_minutos: Number(x.tempo_minutos || 0) })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const set = (c: string) => (e: any) => setForm({ ...form, [c]: e.target.value })
  return (
    <>
      <div className="topo"><h1>Paradas de equipamento</h1>{pode('MAN_PARADAS', 'incluir') && <button className="primario" onClick={() => { setForm({ equipamento_id: '', tipo: 'NAO_PLANEJADA', inicio: agoraLocal(), fim: '', causa_provavel: '', impacto_servico: '', producao_perdida: '', responsavel_id: '', ordem_id: '', eventos: [] }) }}>Registrar parada</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['ABERTA', 'ENCERRADA', 'CANCELADA']} /></div>
      <p className="muted">A parada não planejada é a falha usada no MTBF e no MTTR. Não há sobreposição de paradas do mesmo equipamento; equipamento crítico (A) exige a produção perdida.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Equipamento</th><th>Tipo</th><th>Início</th><th>Fim</th><th className="num">Duração (h)</th><th>Causa</th><th>OS</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${sel?.id === p.id ? ' selecionada' : ''}`} onClick={() => abrir(p.id)}><td>{p.numero}</td><td>{p.equipamento}</td><td>{p.tipo.replace(/_/g, ' ')}</td><td>{dh(p.inicio)}</td><td>{dh(p.fim)}</td><td className="num">{num(p.duracao_horas, 2)}</td><td>{p.causa_provavel.slice(0, 50)}</td><td>{p.ordem_numero ?? ''}</td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma parada.</div>}</div>
      {sel && <>
        <h2>Parada {sel.numero} · {sel.equipamento}</h2>
        <div className="botoes">
          {sel.status === 'ABERTA' && pode('MAN_PARADAS', 'alterar') && <button onClick={() => { setForm({ ...sel, inicio: String(sel.inicio).slice(0, 16), fim: '', producao_perdida: sel.producao_perdida ?? '', responsavel_id: sel.responsavel_id ?? '', ordem_id: sel.ordem_id ?? '', eventos: sel.eventos.map((x: any) => ({ ...x, data: String(x.data).slice(0, 16) })) }) }}>Alterar</button>}
          {sel.status === 'ABERTA' && pode('MAN_PARADAS', 'encerrar') && <button className="primario" onClick={async () => { const fim = await pedirTexto('Fim da parada (AAAA-MM-DDTHH:MM)', agoraLocal()); if (!fim) return; const perda = await pedirTexto('Produção perdida (vazio se não houver)', sel.producao_perdida ?? ''); tentar(() => api(`/manutencao/paradas/${sel.id}/encerrar`, { body: { fim, producao_perdida: perda ? Number(perda) : null } }), setErro, r => { setSel(r); carregar() }) }}>Encerrar</button>}
          {sel.status === 'ABERTA' && pode('MAN_PARADAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento'); if (m) tentar(() => api(`/manutencao/paradas/${sel.id}/cancelar`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Cancelar</button>}
        </div>
        <p className="muted">{sel.impacto_servico}{sel.producao_perdida != null && ` · produção perdida ${num(sel.producao_perdida, 2)}`}{sel.responsavel && ` · ${sel.responsavel}`}</p>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Evento</th><th className="num">Tempo (min)</th></tr></thead>
          <tbody>{sel.eventos.map((x: any) => <tr key={x.id}><td>{dh(x.data)}</td><td>{x.descricao}</td><td className="num">{x.tempo_minutos}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.historico} />
      </>}
      {form && <Modal largo titulo={form.id ? `Parada ${form.numero}` : 'Registrar parada'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Equipamento *<Sel itens={equipamentos} value={form.equipamento_id} rotulo={rotEquip} onChange={v => setForm({ ...form, equipamento_id: v })} /></label>
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['NAO_PLANEJADA', 'PLANEJADA']} /></label>
          <label>Responsável<Sel itens={cad.usuarios} value={form.responsavel_id} rotulo={u => u.nome} onChange={v => setForm({ ...form, responsavel_id: v })} /></label>
          <label className="span2">Início *<input type="datetime-local" value={form.inicio} onChange={set('inicio')} /></label>
          <label className="span2">Fim<input type="datetime-local" value={form.fim} onChange={set('fim')} /></label>
          <label className="span4">Causa provável *<textarea rows={2} value={form.causa_provavel} onChange={set('causa_provavel')} /></label>
          <label className="span3">Impacto no serviço *<input value={form.impacto_servico} onChange={set('impacto_servico')} /></label>
          <label>Produção perdida<input type="number" step="any" value={form.producao_perdida} onChange={set('producao_perdida')} /></label>
        </div>}<h3 className="secao-form">Eventos</h3>{<Grade cad={cad} linhas={form.eventos} setLinhas={l => setForm({ ...form, eventos: l })} nova={{ data: agoraLocal(), descricao: '', tempo_minutos: 0 }}
          colunas={[{ campo: 'data', rotulo: 'Data e hora' }, { campo: 'descricao', rotulo: 'Descrição' }, { campo: 'tempo_minutos', rotulo: 'Tempo (min)', tipo: 'numero' }]} />}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0275 Peças e ferramentas -----------------------------------------------------------------------------------

export function PecasManutencao() {
  const { pode } = useAuth()
  const cad = useCad()
  const equipamentos = useEquipamentos()
  const [filtro, setFiltro] = useState({ tipo: '', abaixo_minimo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/pecas?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/manutencao/pecas/${id}`).then(setSel).catch(e => setErro(e.message))
  const salvar = () => tentar(() => api(form.id ? `/manutencao/pecas/${form.id}` : '/manutencao/pecas', { method: form.id ? 'PUT' : 'POST', body: {
    tipo: form.tipo, equipamento_id: n(form.equipamento_id), produto_id: Number(form.produto_id), local_id: Number(form.local_id), estoque_minimo: Number(form.estoque_minimo), quantidade_reposicao: n(form.quantidade_reposicao) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Gestão de peças e ferramentas</h1>{pode('MAN_PECAS', 'incluir') && <button className="primario" onClick={() => setForm({ tipo: 'PECA', equipamento_id: '', produto_id: '', local_id: '', estoque_minimo: 1, quantidade_reposicao: '' })}>Nova peça</button>}</div>
      <div className="filtros"><Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['PECA', 'FERRAMENTA']} vazio="Todos" />
        <label className="check"><input type="checkbox" checked={!!filtro.abaixo_minimo} onChange={e => setFiltro({ ...filtro, abaixo_minimo: e.target.checked ? 'true' : '' })} />Só abaixo do mínimo</label></div>
      <p className="muted">Disponível, reservado e custo vêm do estoque. A reposição abre a requisição de compra (com o centro de custo do equipamento) e a data prevista pelo lead time da peça compatível.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>SKU</th><th>Local</th><th>Equipamento</th><th className="num">Físico</th><th className="num">Disponível</th><th className="num">Reservado OS</th><th className="num">Mínimo</th><th className="num">Custo</th><th>Reposição</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${sel?.id === p.id ? ' selecionada' : ''}`} onClick={() => abrir(p.id)}><td>{p.tipo}</td><td>{p.produto}</td><td>{p.local}</td><td>{p.equipamento ?? ''}</td><td className="num">{num(p.quantidade_fisica, 2)}</td>
          <td className={`num${p.abaixo_minimo ? ' alerta' : ''}`}>{num(p.quantidade_disponivel, 2)}</td><td className="num">{num(p.reservado_os, 2)}</td><td className="num">{num(p.estoque_minimo, 2)}</td><td className="num">{brl(p.custo_unitario)}</td>
          <td>{p.requisicao_numero ? `Req. ${p.requisicao_numero} · ${dataBR(p.reposicao_prevista)}` : ''}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma peça.</div>}</div>
      {sel && <>
        <h2>{sel.produto} · {sel.local}</h2>
        <div className="botoes">
          {pode('MAN_PECAS', 'alterar') && <button onClick={() => setForm({ ...sel, equipamento_id: sel.equipamento_id ?? '', quantidade_reposicao: sel.quantidade_reposicao ?? '' })}>Alterar</button>}
          {sel.abaixo_minimo && pode('MAN_PECAS', 'requisitar') && <button className="primario" onClick={async () => (await confirmar('Abrir a requisição de compra da reposição?')) && tentar(() => api(`/manutencao/pecas/${sel.id}/requisitar`, { body: {} }), setErro, r => { setSel(r); carregar() })}>Requisitar reposição</button>}
          {pode('MAN_PECAS', 'alterar') && <button className="perigo" onClick={async () => (await confirmar('Inativar a peça?')) && tentar(() => api(`/manutencao/pecas/${sel.id}/inativar`, { body: {} }), setErro, () => { setSel(null); carregar() })}>Inativar</button>}
        </div>
        {sel.requisicao_numero && <p className="muted">Requisição de compra {sel.requisicao_numero} <Situacao s={sel.requisicao_status} /> · reposição prevista {dataBR(sel.reposicao_prevista)}</p>}
        <h2>Saídas</h2>
        <div className="tabela"><table><thead><tr><th>OS</th><th>Data</th><th className="num">Quantidade</th><th className="num">Valor</th><th>Usuário</th><th /></tr></thead>
          <tbody>{sel.saidas.map((x: any) => <tr key={x.id}><td>{x.os}</td><td>{dataBR(x.data)}</td><td className="num">{num(x.quantidade, 2)}</td><td className="num">{brl(x.valor)}</td><td>{x.usuario}</td><td>{x.estornado && <Situacao s="ESTORNADO" />}</td></tr>)}</tbody></table>
          {sel.saidas.length === 0 && <div className="vazio">Sem saídas.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal estreito titulo={form.id ? 'Alterar peça' : 'Nova peça'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v })} opcoes={['PECA', 'FERRAMENTA']} /></label>
          <label className="span2">Equipamento<Sel itens={equipamentos} value={form.equipamento_id} vazio="(ferramenta comum)" rotulo={rotEquip} onChange={v => setForm({ ...form, equipamento_id: v })} /></label>
          <label className="span4">SKU *<Sel itens={cad.produtos} value={form.produto_id} rotulo={cad.rotProduto} onChange={v => setForm({ ...form, produto_id: v })} /></label>
          <label className="span2">Local *<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label>Estoque mínimo<input type="number" step="any" value={form.estoque_minimo} onChange={e => setForm({ ...form, estoque_minimo: e.target.value })} /></label>
          <label>Lote de reposição<input type="number" step="any" value={form.quantidade_reposicao} onChange={e => setForm({ ...form, quantidade_reposicao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0276 Contratos de manutenção ---------------------------------------------------------------------------------

export function ContratosManutencao() {
  const { pode } = useAuth()
  const cad = useCad()
  const equipamentos = useEquipamentos()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/contratos${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/manutencao/contratos/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body: any = {}, metodo?: string) => tentar(() => api(`/manutencao/contratos/${sel.id}/${caminho}`, metodo ? { method: metodo, body } : { body }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/manutencao/contratos/${form.id}` : '/manutencao/contratos', { method: form.id ? 'PUT' : 'POST', body: {
    prestador_id: Number(form.prestador_id), escopo: form.escopo, unidades_cobertas: form.unidades_cobertas, periodicidade: form.periodicidade, modalidade: form.modalidade,
    sla_resposta_horas: Number(form.sla_resposta_horas), sla_solucao_horas: Number(form.sla_solucao_horas), vigencia_inicio: form.vigencia_inicio, vigencia_fim: form.vigencia_fim,
    valor_fixo: n(form.valor_fixo), valor_chamado: n(form.valor_chamado), equipamentos: form.equipamentos.map(Number) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const set = (c: string) => (e: any) => setForm({ ...form, [c]: e.target.value })
  const fornecedores = cad.parceiros.filter(p => p.eh_fornecedor)
  return (
    <>
      <div className="topo"><h1>Contratos de manutenção</h1>{pode('MAN_CONTRATOS', 'incluir') && <button className="primario" onClick={() => { setForm({ prestador_id: '', escopo: '', unidades_cobertas: '', periodicidade: 'MENSAL', modalidade: 'FIXO', sla_resposta_horas: 4, sla_solucao_horas: 24, vigencia_inicio: hoje(), vigencia_fim: hoje(365), valor_fixo: '', valor_chamado: '', equipamentos: [] }) }}>Novo contrato</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RASCUNHO', 'VIGENTE', 'ENCERRADO', 'CANCELADO']} vazio="Todos" /></div>
      <p className="muted">Um equipamento só tem um contrato vigente por período. Os chamados herdam os prazos do SLA; a medição da competência soma o valor fixo e os chamados solucionados, desconta a glosa e gera o título a pagar ao prestador.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Prestador</th><th>Unidades</th><th>Modalidade</th><th>SLA (h)</th><th>Vigência</th><th className="num">Fixo</th><th className="num">Por chamado</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.prestador}</td><td>{c.unidades_cobertas}</td><td>{c.modalidade.replace(/_/g, ' ')}</td><td>{c.sla_resposta_horas} / {c.sla_solucao_horas}</td>
          <td>{dataBR(c.vigencia_inicio)} a {dataBR(c.vigencia_fim)}{c.vencendo && <span className="alerta"> vencendo</span>}</td><td className="num">{brl(c.valor_fixo)}</td><td className="num">{brl(c.valor_chamado)}</td><td><Situacao s={c.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum contrato.</div>}</div>
      {sel && <>
        <h2>Contrato {sel.numero} · {sel.prestador}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('MAN_CONTRATOS', 'alterar') && <button onClick={() => { setForm({ ...sel, valor_fixo: sel.valor_fixo ?? '', valor_chamado: sel.valor_chamado ?? '', equipamentos: sel.equipamentos.map((x: any) => String(x.equipamento_id)) }) }}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('MAN_CONTRATOS', 'ativar') && <button className="primario" onClick={async () => (await confirmar('Ativar o contrato?')) && acao('ativar')}>Ativar</button>}
          {sel.status === 'VIGENTE' && pode('MAN_CONTRATOS', 'alterar') && <button onClick={async () => { const t = await pedirTexto('Ticket do chamado'); if (t) acao('chamados', { ticket: t, abertura: agoraLocal() }) }}>Registrar chamado</button>}
          {['VIGENTE', 'ENCERRADO'].includes(sel.status) && pode('MAN_CONTRATOS', 'medir') && <button onClick={async () => { const c = await pedirTexto('Competência (AAAA-MM)', hoje().slice(0, 7)); const v = c && (await pedirTexto('Vencimento (AAAA-MM-DD)', hoje(10))); const g = v && (await pedirTexto('Glosa', '0')); if (c && v) acao('medicoes', { competencia: c, vencimento: v, glosa: Number(g || 0) }) }}>Medir competência</button>}
          {sel.status === 'VIGENTE' && pode('MAN_CONTRATOS', 'encerrar') && <button onClick={async () => { const m = await pedirMotivo('Motivo do encerramento'); if (m) acao('encerrar', { motivo: m }) }}>Encerrar</button>}
          {['RASCUNHO', 'VIGENTE'].includes(sel.status) && pode('MAN_CONTRATOS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">{sel.escopo} · {sel.periodicidade.toLowerCase()} · equipamentos: {sel.equipamentos.map((x: any) => x.equipamento).join(', ') || 'todas as unidades cobertas'}</p>
        <h2>Chamados</h2>
        <div className="tabela"><table><thead><tr><th>Ticket</th><th>OS</th><th>Abertura</th><th>Prazo de resposta</th><th>Prazo de solução</th><th>Resposta</th><th>Solução</th><th>SLA</th><th>Medição</th><th /></tr></thead>
          <tbody>{sel.chamados.map((ch: any) => <tr key={ch.id}><td>{ch.ticket}</td><td>{ch.ordem_numero ?? ''}</td><td>{dh(ch.abertura)}</td><td>{dh(ch.prazo_resposta)}</td><td>{dh(ch.prazo_solucao)}</td><td>{dh(ch.resposta_em)}</td><td>{dh(ch.solucao_em)}</td>
            <td>{ch.dentro_sla === null ? '' : <Situacao s={ch.dentro_sla ? 'OK' : 'VENCIDO'} />}</td><td>{ch.medicao_id ? `#${ch.medicao_id}` : ''}</td>
            <td>{!ch.medicao_id && !ch.solucao_em && pode('MAN_CONTRATOS', 'alterar') && <button className="pequeno" onClick={() => acao(`chamados/${ch.id}`, { resposta_em: ch.resposta_em ?? agoraLocal(), solucao_em: agoraLocal() }, 'PUT')}>Solucionado</button>}</td></tr>)}</tbody></table>
          {sel.chamados.length === 0 && <div className="vazio">Sem chamados.</div>}</div>
        <h2>Medições</h2>
        <div className="tabela"><table><thead><tr><th>Competência</th><th className="num">Fixo</th><th className="num">Chamados</th><th className="num">Fora do SLA</th><th className="num">Variável</th><th className="num">Glosa</th><th className="num">Total</th><th>Vencimento</th><th>Situação</th><th /></tr></thead>
          <tbody>{(sel.medicoes ?? []).map((m: any) => <tr key={m.id}><td>{m.competencia}</td><td className="num">{brl(m.valor_fixo)}</td><td className="num">{m.chamados}</td><td className="num">{m.chamados_fora_sla}</td><td className="num">{brl(m.valor_chamados)}</td><td className="num">{brl(m.glosa)}</td><td className="num">{brl(m.valor_total)}</td><td>{dataBR(m.vencimento)}</td><td><Situacao s={m.status} /></td>
            <td>{m.status === 'LANCADA' && pode('MAN_CONTRATOS', 'medir') && <button className="pequeno perigo" onClick={async () => { const mo = await pedirMotivo('Motivo do cancelamento da medição'); if (mo) acao(`medicoes/${m.id}/cancelar`, { motivo: mo }) }}>Cancelar</button>}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Contrato ${form.numero}` : 'Novo contrato de manutenção'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        
        <h3 className="secao-form">Identificação e operação</h3>{<div className="form">
          <label className="span2">Prestador *<Sel itens={fornecedores} value={form.prestador_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, prestador_id: v })} /></label>
          <label className="span2">Unidades cobertas *<input value={form.unidades_cobertas} onChange={set('unidades_cobertas')} /></label>
          <label className="span4">Escopo *<textarea rows={3} value={form.escopo} onChange={set('escopo')} /></label>
          <label>Periodicidade<Opcoes valor={form.periodicidade} onChange={v => setForm({ ...form, periodicidade: v })} opcoes={['MENSAL', 'TRIMESTRAL', 'SEMESTRAL', 'ANUAL']} /></label>
          <label>SLA resposta (h)<input type="number" value={form.sla_resposta_horas} onChange={set('sla_resposta_horas')} /></label>
          <label>SLA solução (h)<input type="number" value={form.sla_solucao_horas} onChange={set('sla_solucao_horas')} /></label>
          <label />
          <label>Vigência início<input type="date" value={form.vigencia_inicio} onChange={set('vigencia_inicio')} /></label>
          <label>Fim<input type="date" value={form.vigencia_fim} onChange={set('vigencia_fim')} /></label>
        </div>}
        <h3 className="secao-form">Valores e cálculos</h3>{<div className="form">
          <label>Modalidade<Opcoes valor={form.modalidade} onChange={v => setForm({ ...form, modalidade: v })} opcoes={['FIXO', 'POR_CHAMADO', 'MISTO']} /></label>
          <label>Valor fixo<input type="number" step="0.01" disabled={form.modalidade === 'POR_CHAMADO'} value={form.valor_fixo} onChange={set('valor_fixo')} /></label>
          <label>Valor por chamado<input type="number" step="0.01" disabled={form.modalidade === 'FIXO'} value={form.valor_chamado} onChange={set('valor_chamado')} /></label>
        </div>}
        <h3 className="secao-form">Equipamentos cobertos</h3>{<div className="form">{equipamentos.map(e => <label key={e.id} className="check span2"><input type="checkbox" checked={form.equipamentos.includes(String(e.id))} onChange={ev => setForm({ ...form, equipamentos: ev.target.checked ? [...form.equipamentos, String(e.id)] : form.equipamentos.filter((x: string) => x !== String(e.id)) })} />{rotEquip(e)}</label>)}</div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0277 Inspeção de facilities ------------------------------------------------------------------------------------

export function InspecoesFacilities() {
  const { pode } = useAuth()
  const equipamentos = useEquipamentos()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/manutencao/inspecoes${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [conc, setConc] = useState<any>(null)
  const abrir = (id: number) => api(`/manutencao/inspecoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const salvar = () => tentar(() => api(form.id ? `/manutencao/inspecoes/${form.id}` : '/manutencao/inspecoes', { method: form.id ? 'PUT' : 'POST', body: {
    unidade: form.unidade, local: form.local, equipamento_id: n(form.equipamento_id), checklist: form.checklist, tecnico: form.tecnico, data: form.data, itens: form.itens.map((x: any) => ({ criterio: x.criterio })) } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const set = (c: string) => (e: any) => setForm({ ...form, [c]: e.target.value })
  const muda = (i: number, campo: string, v: any) => setConc({ ...conc, itens: conc.itens.map((x: any, j: number) => (j === i ? { ...x, [campo]: v } : x)) })
  return (
    <>
      <div className="topo"><h1>Inspeção de facilities</h1>{pode('MAN_INSPECOES', 'incluir') && <button className="primario" onClick={() => setForm({ unidade: '', local: '', equipamento_id: '', checklist: '', tecnico: '', data: hoje(), itens: [{ criterio: '' }] })}>Programar inspeção</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['PROGRAMADA', 'REALIZADA', 'CANCELADA']} /></div>
      <p className="muted">Não conformidade exige foto e a classificação do risco; risco médio ou maior exige o plano de adequação; risco alto ou crítico em equipamento abre a solicitação de manutenção.</p>
      {erro && !form && !conc && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Unidade</th><th>Local</th><th>Equipamento</th><th>Checklist</th><th>Técnico</th><th>Risco</th><th>NC</th><th>Solicitação</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrir(i.id)}><td>{i.numero}</td><td>{dataBR(i.data)}</td><td>{i.unidade}</td><td>{i.local}</td><td>{i.equipamento ?? ''}</td><td>{i.checklist}</td><td>{i.tecnico}</td><td>{i.risco_detectado ?? ''}</td><td className="num">{i.nao_conformes}</td><td>{i.solicitacao_numero ?? ''}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma inspeção.</div>}</div>
      {sel && <>
        <h2>Inspeção {sel.numero} · {sel.checklist}</h2>
        <div className="botoes">
          {sel.status === 'PROGRAMADA' && pode('MAN_INSPECOES', 'alterar') && <button onClick={() => setForm({ ...sel, equipamento_id: sel.equipamento_id ?? '', itens: sel.itens.map((x: any) => ({ criterio: x.criterio })) })}>Alterar</button>}
          {sel.status === 'PROGRAMADA' && pode('MAN_INSPECOES', 'concluir') && <button className="primario" onClick={() => setConc({ risco_detectado: '', plano_de_adequacao: '', itens: sel.itens.map((x: any) => ({ id: x.id, criterio: x.criterio, resultado: 'CONFORME', foto: '', observacao: '' })) })}>Registrar resultado</button>}
          {sel.status === 'PROGRAMADA' && pode('MAN_INSPECOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento'); if (m) tentar(() => api(`/manutencao/inspecoes/${sel.id}/cancelar`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Cancelar</button>}
        </div>
        {sel.plano_de_adequacao && <p className="muted">Plano de adequação: {sel.plano_de_adequacao}</p>}
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Resultado</th><th>Foto</th><th>Observação</th></tr></thead>
          <tbody>{sel.itens.map((x: any) => <tr key={x.id}><td>{x.criterio}</td><td><Situacao s={x.resultado} /></td><td>{x.foto ?? ''}</td><td>{x.observacao ?? ''}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Inspeção ${form.numero}` : 'Programar inspeção'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Unidade *<input value={form.unidade} onChange={set('unidade')} /></label>
          <label className="span2">Local *<input value={form.local} onChange={set('local')} /></label>
          <label className="span2">Equipamento<Sel itens={equipamentos} value={form.equipamento_id} vazio="(instalação)" rotulo={rotEquip} onChange={v => setForm({ ...form, equipamento_id: v })} /></label>
          <label className="span2">Checklist *<input value={form.checklist} onChange={set('checklist')} /></label>
          <label className="span2">Técnico *<input value={form.tecnico} onChange={set('tecnico')} /></label>
          <label>Data<input type="date" value={form.data} onChange={set('data')} /></label>
        </div>
        <h2>Itens verificados</h2>
        <Grade cad={useCadVazio} linhas={form.itens} setLinhas={l => setForm({ ...form, itens: l })} nova={{ criterio: '' }} colunas={[{ campo: 'criterio', rotulo: 'Critério' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
      {conc && <Modal largo titulo={`Resultado da inspeção ${sel.numero}`} onFechar={() => setConc(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="tabela"><table><thead><tr><th>Critério</th><th>Resultado</th><th>Foto</th><th>Observação</th></tr></thead>
          <tbody>{conc.itens.map((x: any, i: number) => <tr key={x.id}><td>{x.criterio}</td><td><Opcoes valor={x.resultado} onChange={v => muda(i, 'resultado', v)} opcoes={['CONFORME', 'NAO_CONFORME', 'NAO_APLICAVEL']} /></td>
            <td><input value={x.foto} placeholder={x.resultado === 'NAO_CONFORME' ? 'obrigatória' : ''} onChange={e => muda(i, 'foto', e.target.value)} /></td><td><input value={x.observacao} onChange={e => muda(i, 'observacao', e.target.value)} /></td></tr>)}</tbody></table></div>
        <div className="form">
          <label>Risco detectado<select value={conc.risco_detectado} onChange={e => setConc({ ...conc, risco_detectado: e.target.value })}><option value="">(nenhum)</option>{['NENHUM', 'BAIXO', 'MEDIO', 'ALTO', 'CRITICO'].map(r => <option key={r}>{r}</option>)}</select></label>
          <label className="span3">Plano de adequação<textarea rows={2} value={conc.plano_de_adequacao} onChange={e => setConc({ ...conc, plano_de_adequacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setConc(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/manutencao/inspecoes/${sel.id}/concluir`, { body: {
          risco_detectado: conc.risco_detectado || null, plano_de_adequacao: conc.plano_de_adequacao || null, itens: conc.itens.map((x: any) => ({ id: x.id, resultado: x.resultado, foto: x.foto || null, observacao: x.observacao || null })) } }), setErro, r => { setConc(null); setSel(r); carregar() })}>Concluir</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0278 Indicadores ----------------------------------------------------------------------------------------------

export function IndicadoresManutencao() {
  const equipamentos = useEquipamentos()
  const [filtro, setFiltro] = useState({ inicio: hoje().slice(0, 8) + '01', fim: hoje(), equipamento_id: '', unidade: '' })
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { setErro(''); api(`/manutencao/indicadores?${qs(filtro)}`).then(setD).catch(e => setErro(e.message)) }, [filtro])
  const h = (v: any) => (v === null || v === undefined ? '—' : `${num(v, 1)} h`)
  const kpi = (rotulo: string, valor: any, alerta = false) => <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{rotulo}</div><div className="valor">{valor}</div></div>
  return (
    <>
      <div className="topo"><h1>Indicadores da manutenção</h1></div>
      <div className="filtros">
        <label>Início<input type="date" value={filtro.inicio} onChange={e => setFiltro({ ...filtro, inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={filtro.fim} onChange={e => setFiltro({ ...filtro, fim: e.target.value })} /></label>
        <label>Equipamento<Sel itens={equipamentos} value={filtro.equipamento_id} vazio="Todos" rotulo={rotEquip} onChange={v => setFiltro({ ...filtro, equipamento_id: v })} /></label>
        <label>Unidade física<input value={filtro.unidade} onChange={e => setFiltro({ ...filtro, unidade: e.target.value })} /></label></div>
      <p className="muted">Falha é a parada não planejada iniciada no período. MTBF = (horas do período − horas em falha) ÷ falhas; MTTR = horas em falha ÷ falhas; disponibilidade = horas sem parada ÷ horas do período. Custo das OS concluídas no período; contratos pela medição.</p>
      {erro && <div className="erro">{erro}</div>}
      {d && <>
        <div className="cards">
          {kpi('MTBF', h(d.mtbf_horas))}{kpi('MTTR', h(d.mttr_horas))}
          {kpi('Disponibilidade', d.disponibilidade === null ? '—' : `${num(d.disponibilidade, 1)}%`, d.disponibilidade !== null && d.disponibilidade < 95)}
          {kpi('Falhas', d.falhas, d.falhas > 0)}{kpi('Backlog', `${d.backlog_os} OS · ${num(d.backlog_horas, 1)} h`)}
          {kpi('Preventivas vencidas', d.preventivas_vencidas, d.preventivas_vencidas > 0)}
          {kpi('% preventiva', d.percentual_preventiva === null ? '—' : `${num(d.percentual_preventiva, 0)}%`)}
          {kpi('Custo das OS', brl(d.custo_manutencao))}{kpi('Peças', brl(d.custo_pecas))}{kpi('Mão de obra', brl(d.custo_mao_obra))}
          {kpi('Terceiros', brl(d.custo_terceiros))}{kpi('Contratos (medição)', brl(d.custo_contratos))}
        </div>
        <h2>Por equipamento</h2>
        <div className="tabela"><table><thead><tr><th>Equipamento</th><th>Crit.</th><th className="num">Falhas</th><th className="num">MTBF</th><th className="num">MTTR</th><th className="num">Disponib.</th><th className="num">Backlog</th><th className="num">Prev. vencidas</th><th className="num">OS concluídas</th><th className="num">Custo</th><th>Situação</th></tr></thead>
          <tbody>{d.equipamentos.map((x: any) => <tr key={x.equipamento_id}><td>{x.equipamento}</td><td>{x.criticidade}</td><td className="num">{x.falhas}</td><td className="num">{h(x.mtbf_horas)}</td><td className="num">{h(x.mttr_horas)}</td>
            <td className="num">{x.disponibilidade === null ? '—' : `${num(x.disponibilidade, 1)}%`}</td><td className="num">{x.backlog_os}</td><td className="num">{x.preventivas_vencidas}</td><td className="num">{x.os_concluidas}</td><td className="num">{brl(x.custo_manutencao)}</td><td><Situacao s={x.status} /></td></tr>)}</tbody></table>
          {d.equipamentos.length === 0 && <div className="vazio">Sem equipamentos no filtro.</div>}</div>
      </>}
    </>
  )
}

// ---- Parâmetros ---------------------------------------------------------------------------------------------------------

export function ParametrosManutencao() {
  const { pode } = useAuth()
  const cad = useCad()
  const [p, setP] = useState<any>(null)
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  useEffect(() => { api('/manutencao/parametros').then(setP).catch(e => setErro(e.message)); api('/cadastros/naturezas').then(setNaturezas).catch(() => undefined) }, [])
  if (!p) return <>{erro && <div className="erro">{erro}</div>}</>
  return (
    <>
      <div className="topo"><h1>Parâmetros da manutenção</h1></div>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="aviso">{ok}</div>}
      <div className="form">
        <label>Custo da hora técnica<input type="number" step="0.01" value={p.custo_hora_padrao} onChange={e => setP({ ...p, custo_hora_padrao: e.target.value })} /></label>
        <label>Antecedência da preventiva (dias)<input type="number" value={p.dias_antecedencia_preventiva} onChange={e => setP({ ...p, dias_antecedencia_preventiva: e.target.value })} /></label>
        <label>Alerta de garantia (dias)<input type="number" value={p.dias_alerta_garantia} onChange={e => setP({ ...p, dias_alerta_garantia: e.target.value })} /></label>
        <label />
        <label className="span2">Despesa de manutenção<Sel itens={cad.contas} value={p.conta_despesa_id} vazio="(sem apropriação)" rotulo={cad.rotConta} onChange={v => setP({ ...p, conta_despesa_id: v })} /></label>
        <label className="span2">Estoque de peças<Sel itens={cad.contas} value={p.conta_estoque_id} vazio="(a do estoque)" rotulo={cad.rotConta} onChange={v => setP({ ...p, conta_estoque_id: v })} /></label>
        <label className="span2">Natureza dos títulos a pagar<Sel itens={naturezas} value={p.natureza_pagar_id} vazio="(nenhuma)" rotulo={x => `${x.codigo} - ${x.descricao}`} onChange={v => setP({ ...p, natureza_pagar_id: v })} /></label>
      </div>
      {pode('MAN_PARAMETROS', 'alterar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/manutencao/parametros', { method: 'PUT', body: {
        custo_hora_padrao: Number(p.custo_hora_padrao || 0), conta_despesa_id: n(p.conta_despesa_id), conta_estoque_id: n(p.conta_estoque_id), natureza_pagar_id: n(p.natureza_pagar_id),
        dias_antecedencia_preventiva: Number(p.dias_antecedencia_preventiva), dias_alerta_garantia: Number(p.dias_alerta_garantia) } }), setErro, r => { setP(r); setOk('Parâmetros salvos') })}>Salvar</button></div>}
    </>
  )
}
