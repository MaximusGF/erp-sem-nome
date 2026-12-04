// claude-2 — Engenharia de Sistemas (04/12/2026): portal de demandas, detalhe com triagem, homologação, base de
// conhecimento, incidentes e problemas (fluxo do PDF "Processo_dados_sistemas"; o aprendizado contínuo foi retirado).
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar, pedirTexto } from '../components/Dialogo'
import {
  AJUDA_CRITICIDADE, AJUDA_URGENCIA, Anexos, B, CRITICIDADE, Conversa, DECISOES, Historico, Kpi, MODULOS_ERP, PRIORIDADE,
  Prioridade, SITUACAO, Situacao, Sla, URGENCIA, idOuNulo, quando, textoOuNulo, useAcao,
} from './ti_comum'

const FECHADAS = ['CONCLUIDA', 'DUPLICADA', 'REJEITADA', 'TRANSFORMADA', 'CANCELADA']
const ANTES_DA_EXECUCAO = ['ABERTA', 'AGUARDANDO_GESTOR', 'AGUARDANDO_TRIAGEM', 'EM_TRIAGEM', 'AGUARDANDO_INFORMACOES', 'DEVOLVIDA',
  'EM_ESTUDO', 'EM_BACKLOG']

// ---- Portal ------------------------------------------------------------------------------------------------------

function NovaDemanda({ onFechar, onCriada }: { onFechar: () => void; onCriada: (id: number) => void }) {
  const [tipos, setTipos] = useState<any[]>([])
  const [opcoes, setOpcoes] = useState<any>({ departamentos: [], sistemas: [] })
  const [f, setF] = useState<any>({ tipo_codigo: '', area: '', departamento_id: '', titulo: '', descricao: '', resultado_esperado: '',
    beneficio: '', modulo_erp: '', sistema_origem: '', produto_id: '', pessoas_afetadas: 1, prazo_desejado: '', criticidade: 'MEDIA',
    urgencia: 'PLANEJADA', impacto_negocio: 3 })
  const [parecidas, setParecidas] = useState<{ demandas: any[]; artigos: any[] }>({ demandas: [], artigos: [] })
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  useEffect(() => {
    api<any[]>(`${B}/tipos`).then(setTipos).catch(e => setErro(e.message))
    api(`${B}/opcoes`).then(o => {
      setOpcoes(o)
      if (o.meu_departamento) set('departamento_id', String(o.meu_departamento))
    }).catch(() => undefined)
  }, [])
  // antes de abrir: mostra demandas parecidas (para acompanhar em vez de duplicar) e artigos que talvez resolvam
  useEffect(() => {
    if (f.titulo.trim().length < 6) { setParecidas({ demandas: [], artigos: [] }); return }
    const t = window.setTimeout(() => {
      api(`${B}/demandas/similares?titulo=${encodeURIComponent(f.titulo.trim())}&descricao=${encodeURIComponent(f.descricao.slice(0, 600))}`)
        .then(setParecidas).catch(() => undefined)
    }, 500)
    return () => window.clearTimeout(t)
  }, [f.titulo, f.descricao])
  const tipo = tipos.find(t => t.codigo === f.tipo_codigo)
  const enviar = async () => {
    setOcupado(true); setErro('')
    try {
      const d = await api(`${B}/demandas`, { method: 'POST', body: {
        ...f, departamento_id: idOuNulo(f.departamento_id), produto_id: idOuNulo(f.produto_id), modulo_erp: f.modulo_erp || null,
        sistema_origem: textoOuNulo(f.sistema_origem), resultado_esperado: textoOuNulo(f.resultado_esperado),
        beneficio: textoOuNulo(f.beneficio), prazo_desejado: f.prazo_desejado || null, pessoas_afetadas: Number(f.pessoas_afetadas) || 1 } })
      onCriada(d.id)
    } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }
  const observar = async (id: number) => {
    try { await api(`${B}/demandas/${id}/observar`, { method: 'POST' }); onCriada(id) } catch (e: any) { setErro(e.message) }
  }
  const pronto = tipo && f.area.trim().length >= 2 && f.titulo.trim().length >= 5 && f.descricao.trim().length >= 10
  return <Modal titulo="Nova demanda ao setor de sistemas" onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <h3>1. O que você precisa?</h3>
    <div className="ti-tipos">
      {tipos.map(t => <button key={t.codigo} type="button" disabled={!t.pode_abrir} className={`ti-tipo${f.tipo_codigo === t.codigo ? ' on' : ''}`}
        onClick={() => set('tipo_codigo', t.codigo)} title={t.pode_abrir ? '' : 'Tipo restrito: peça ao seu gestor'}>
        <b>{t.nome}</b><span>{t.ajuda}</span>
        {(t.restrito || t.exige_gestor_area || t.aprovacao_automatica) && <small className="muted">
          {[t.restrito && 'restrito', t.exige_gestor_area && 'passa pelo gestor da área',
            t.aprovacao_automatica && 'entra direto no fluxo contínuo'].filter(Boolean).join(' · ')}</small>}
      </button>)}
    </div>
    {tipo && <>
      <h3>2. Conte o problema</h3>
      <div className="form">
        <label className="span2">Título<input value={f.titulo} onChange={e => set('titulo', e.target.value)} maxLength={150} autoFocus
          placeholder="Em uma frase: o que precisa ou o que está errado" /></label>
        <label className="span2">Descrição<textarea rows={4} value={f.descricao} onChange={e => set('descricao', e.target.value)}
          placeholder="Como é hoje, onde acontece, desde quando, passo a passo para ver o problema" /></label>
        <label className="span2">Resultado esperado<textarea rows={2} value={f.resultado_esperado} onChange={e => set('resultado_esperado', e.target.value)}
          placeholder="Como você vai saber que ficou pronto (vira o critério de aceite)" /></label>
        <label className="span2">Benefício para o negócio<textarea rows={2} value={f.beneficio} onChange={e => set('beneficio', e.target.value)}
          placeholder="Tempo poupado, erro evitado, venda, exigência legal…" /></label>
      </div>
      {(parecidas.demandas.length > 0 || parecidas.artigos.length > 0) && <div className="ti-parecidas">
        {parecidas.artigos.length > 0 && <><b>Isto talvez já resolva:</b><ul>
          {parecidas.artigos.map(a => <li key={a.id}><Link to={`/ti/conhecimento?artigo=${a.id}`} target="_blank">{a.codigo} — {a.titulo}</Link></li>)}</ul></>}
        {parecidas.demandas.length > 0 && <><b>Pedidos parecidos já abertos:</b><ul>
          {parecidas.demandas.map(d => <li key={d.id}>{d.numero} — {d.titulo} <Situacao s={d.status} />{' '}
            <button className="link" onClick={() => observar(d.id)}>Acompanhar este em vez de abrir outro</button></li>)}</ul></>}
      </div>}
      <h3>3. Tamanho e pressa</h3>
      <div className="form">
        <label>Criticidade<select value={f.criticidade} onChange={e => set('criticidade', e.target.value)}>
          {Object.entries(CRITICIDADE).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>
          <small className="muted">{AJUDA_CRITICIDADE[f.criticidade]}</small></label>
        <label>Urgência<select value={f.urgencia} onChange={e => set('urgencia', e.target.value)}>
          {Object.entries(URGENCIA).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>
          <small className="muted">{AJUDA_URGENCIA[f.urgencia]}</small></label>
        <label>Impacto no negócio<select value={f.impacto_negocio} onChange={e => set('impacto_negocio', Number(e.target.value))}>
          {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n} — {['muito baixo', 'baixo', 'médio', 'alto', 'muito alto'][n - 1]}</option>)}</select></label>
        <label>Pessoas afetadas<input type="number" min={1} value={f.pessoas_afetadas} onChange={e => set('pessoas_afetadas', e.target.value)} /></label>
        <label>Prazo desejado<input type="date" min={hoje()} value={f.prazo_desejado} onChange={e => set('prazo_desejado', e.target.value)} /></label>
      </div>
      <h3>4. Onde</h3>
      <div className="form">
        <label>Sua área ou loja<input value={f.area} onChange={e => set('area', e.target.value)} placeholder="Ex.: Comercial — loja Manaus" maxLength={80} /></label>
        <label>Departamento<select value={f.departamento_id} onChange={e => set('departamento_id', e.target.value)}>
          <option value="">—</option>{opcoes.departamentos.map((d: any) => <option key={d.id} value={d.id}>{d.nome}</option>)}</select></label>
        <label>Sistema<select value={f.produto_id} onChange={e => set('produto_id', e.target.value)}>
          <option value="">Não sei / outro</option>{opcoes.sistemas.map((s: any) => <option key={s.id} value={s.id}>{s.nome}</option>)}</select></label>
        <label>Módulo do ERP<select value={f.modulo_erp} onChange={e => set('modulo_erp', e.target.value)}>
          <option value="">Não sei</option>{Object.entries(MODULOS_ERP).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
        <label>Sistema usado hoje<input value={f.sistema_origem} onChange={e => set('sistema_origem', e.target.value)} placeholder="Ex.: Collab, planilha" maxLength={60} /></label>
      </div>
    </>}
    <div className="botoes"><button onClick={onFechar}>Cancelar</button>
      <button className="primario" disabled={!pronto || ocupado} onClick={enviar}>Enviar demanda</button></div>
  </Modal>
}

export function PortalDemandas() {
  const { pode } = useAuth()
  const nav = useNavigate()
  const [escopo, setEscopo] = useState<'minhas' | 'area' | 'todas' | 'fila'>('minhas')
  const [lista, setLista] = useState<any[]>([])
  const [painel, setPainel] = useState<any>(null)
  const [nova, setNova] = useState(false)
  const [q, setQ] = useState('')
  const [abertas, setAbertas] = useState(true)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    setErro('')
    const url = escopo === 'fila' ? `${B}/demandas/fila-publica`
      : `${B}/demandas?escopo=${escopo}&abertas=${abertas}${q ? `&q=${encodeURIComponent(q)}` : ''}`
    api<any[]>(url).then(setLista).catch(e => { setLista([]); setErro(e.message) })
    api(`${B}/painel/meu`).then(setPainel).catch(() => undefined)
  }, [escopo, abertas, q])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Demandas ao setor de sistemas</h1>
      {pode('TIP_DEMANDAS', 'incluir') && <button className="primario" onClick={() => setNova(true)}>Nova demanda</button>}</div>
    <p className="muted">Abra o pedido, acompanhe cada etapa e confirme no fim se resolveu. O setor classifica (extra alto, alto, médio,
      baixo), organiza a fila e entrega em sprints de até um mês.</p>
    {painel && <div className="cards">
      <Kpi rotulo="Minhas demandas" valor={painel.total} />
      <Kpi rotulo="Em aberto" valor={painel.abertas} />
      <Kpi rotulo="Esperando por mim" valor={painel.esperando_por_mim.length} alerta={painel.esperando_por_mim.length > 0} />
      <Kpi rotulo="Tempo até implantar" valor={painel.lead_time_dias != null ? `${painel.lead_time_dias} dias` : '—'} />
    </div>}
    {painel?.esperando_por_mim?.length > 0 && <div className="ti-pendencias"><b>Esperando por você</b><ul>
      {painel.esperando_por_mim.map((x: any, k: number) => <li key={k}>
        <Link to={x.item_id ? '/ti/homologacoes' : `/ti/demandas/${x.id}`}>{x.numero ? `${x.numero} — ` : ''}{x.titulo}</Link>
        <span className="muted"> · {x.acao}</span></li>)}</ul></div>}
    {erro && <div className="erro">{erro}</div>}
    <div className="abas">
      <button className={escopo === 'minhas' ? 'ativa' : ''} onClick={() => setEscopo('minhas')}>Minhas e que acompanho</button>
      {pode('TIP_DEMANDAS', 'gerir_area') && <button className={escopo === 'area' ? 'ativa' : ''} onClick={() => setEscopo('area')}>Do meu departamento</button>}
      {(pode('TIP_DEMANDAS', 'ver_todas') || pode('TIP_TRIAGEM', 'triar')) &&
        <button className={escopo === 'todas' ? 'ativa' : ''} onClick={() => setEscopo('todas')}>Todas</button>}
      <button className={escopo === 'fila' ? 'ativa' : ''} onClick={() => setEscopo('fila')}>Fila do setor</button>
    </div>
    {escopo !== 'fila' && <div className="filtros">
      <label>Buscar<input value={q} onChange={e => setQ(e.target.value)} placeholder="Número, título ou área" /></label>
      <label className="check"><input type="checkbox" checked={abertas} onChange={e => setAbertas(e.target.checked)} /> Só em aberto</label>
    </div>}
    {escopo === 'fila' && <p className="muted">O que o setor está tratando agora. Demandas de tipo restrito aparecem sem o título.</p>}
    <div className="tabela"><table><thead><tr><th>Número</th><th>Título</th><th>Tipo</th><th>{escopo === 'fila' ? 'Departamento' : 'Solicitante'}</th>
      <th>Prioridade</th><th>Situação</th><th>{escopo === 'fila' ? 'Previsão' : 'SLA'}</th><th>Aberta em</th></tr></thead><tbody>
      {lista.map(d => <tr key={d.id} className={d.restrita ? '' : 'clicavel'} onClick={() => !d.restrita && (escopo !== 'fila' || d.minha || pode('TIP_DEMANDAS', 'ver_todas'))
        && nav(`/ti/demandas/${d.id}`)}>
        <td>{d.numero}</td><td>{d.titulo}{d.minha && escopo === 'fila' && <span className="muted"> · minha</span>}</td>
        <td>{d.tipo_nome ?? d.tipo}</td><td>{escopo === 'fila' ? d.departamento : d.solicitante}</td>
        <td><Prioridade p={d.prioridade} /></td><td><Situacao s={d.status} /></td>
        <td>{escopo === 'fila' ? dataBR(d.previsao) || '—' : <Sla s={d.sla?.solucao ?? d.sla?.primeira_resposta} />}</td>
        <td>{dataBR(d.criado_em ?? d.aberta_em)}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nada por aqui.</div>}</div>
    {nova && <NovaDemanda onFechar={() => setNova(false)} onCriada={id => { setNova(false); nav(`/ti/demandas/${id}`) }} />}
  </>
}

// ---- Detalhe da demanda ------------------------------------------------------------------------------------------

function Classificar({ d, onFechar, onFeito }: { d: any; onFechar: () => void; onFeito: () => void }) {
  const { pode } = useAuth()
  const [f, setF] = useState<any>({ criticidade: d.criticidade, urgencia: d.urgencia, impacto_negocio: d.impacto_negocio, risco: d.risco,
    pessoas_afetadas: d.pessoas_afetadas, prioridade: '', justificativa: '' })
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  const salvar = async () => {
    setErro('')
    try {
      await api(`${B}/demandas/${d.id}/classificar`, { method: 'POST', body: { ...f, prioridade: f.prioridade || null,
        justificativa: textoOuNulo(f.justificativa), pessoas_afetadas: Number(f.pessoas_afetadas) || 1 } })
      onFeito()
    } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={`Classificar ${d.numero}`} onFechar={onFechar}>
    {erro && <div className="erro">{erro}</div>}
    {d.recomendacao && <div className="ti-recomendacao">Recomendação: <Prioridade p={d.recomendacao.prioridade} /> ({d.recomendacao.pontos} pontos)
      <ul>{d.recomendacao.motivos.map((m: string, k: number) => <li key={k}>{m}</li>)}</ul></div>}
    <div className="form">
      <label>Criticidade<select value={f.criticidade} onChange={e => set('criticidade', e.target.value)}>
        {Object.entries(CRITICIDADE).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label>Urgência<select value={f.urgencia} onChange={e => set('urgencia', e.target.value)}>
        {Object.entries(URGENCIA).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label>Impacto no negócio (1–5)<input type="number" min={1} max={5} value={f.impacto_negocio} onChange={e => set('impacto_negocio', Number(e.target.value))} /></label>
      <label>Risco (1–5)<input type="number" min={1} max={5} value={f.risco} onChange={e => set('risco', Number(e.target.value))} /></label>
      <label>Pessoas afetadas<input type="number" min={1} value={f.pessoas_afetadas} onChange={e => set('pessoas_afetadas', e.target.value)} /></label>
      <label>Prioridade<select value={f.prioridade} onChange={e => set('prioridade', e.target.value)}>
        <option value="">A recomendada pelo cálculo</option>
        {Object.entries(PRIORIDADE).map(([k, t]) => <option key={k} value={k} disabled={!pode('TIP_TRIAGEM', 'priorizar')}>{t}</option>)}</select></label>
      <label className="span2">Justificativa{f.prioridade ? ' (obrigatória ao mudar a recomendada)' : ''}
        <textarea rows={2} value={f.justificativa} onChange={e => set('justificativa', e.target.value)} /></label>
    </div>
    <p className="muted">A classificação guarda a memória do cálculo. Mudar a prioridade recomendada exige a permissão de priorizar e fica auditada.</p>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={salvar}>Classificar</button></div>
  </Modal>
}

const PERGUNTAS: [string, string, 'sim' | 'texto' | 'horas'][] = [
  ['av_problema_existe', 'O problema existe mesmo?', 'sim'], ['av_sistema_existente', 'Já existe sistema que faz isso? Qual?', 'texto'],
  ['av_corrigir_existente', 'Dá para resolver corrigindo o que existe?', 'sim'], ['av_nova_aplicacao', 'Precisa de aplicação nova?', 'sim'],
  ['av_integracoes', 'Integrações necessárias', 'texto'], ['av_setores_afetados', 'Setores afetados', 'texto'],
  ['av_custo_horas', 'Custo estimado (horas)', 'horas'], ['av_riscos_seguranca', 'Riscos de segurança e dados', 'texto'],
  ['av_dependencias', 'Dependências técnicas', 'texto'], ['av_beneficio', 'Benefício esperado (visão técnica)', 'texto'],
]

function Avaliar({ d, onFechar, onFeito }: { d: any; onFechar: () => void; onFeito: () => void }) {
  const [f, setF] = useState<any>(Object.fromEntries(PERGUNTAS.map(([k]) => [k, d[k] ?? (k === 'av_custo_horas' ? '' : null)])))
  const [erro, setErro] = useState('')
  const salvar = async () => {
    setErro('')
    const corpo: any = {}
    for (const [k, , tipo] of PERGUNTAS) corpo[k] = tipo === 'horas' ? idOuNulo(f[k]) : tipo === 'texto' ? textoOuNulo(f[k]) : f[k]
    try { await api(`${B}/demandas/${d.id}/avaliar`, { method: 'POST', body: corpo }); onFeito() } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={`Avaliação técnica — ${d.numero}`} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">{PERGUNTAS.map(([k, rot, tipo]) => tipo === 'sim'
      ? <label key={k}>{rot}<select value={f[k] == null ? '' : f[k] ? 's' : 'n'} onChange={e => setF({ ...f, [k]: e.target.value === '' ? null : e.target.value === 's' })}>
          <option value="">Não avaliado</option><option value="s">Sim</option><option value="n">Não</option></select></label>
      : tipo === 'horas' ? <label key={k}>{rot}<input type="number" min={0} value={f[k] ?? ''} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>
        : <label key={k} className="span2">{rot}<textarea rows={2} value={f[k] ?? ''} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>)}</div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={salvar}>Salvar avaliação</button></div>
  </Modal>
}

function Decidir({ d, onFechar, onFeito }: { d: any; onFechar: () => void; onFeito: () => void }) {
  const { pode } = useAuth()
  const [tipos, setTipos] = useState<any[]>([])
  const [projetos, setProjetos] = useState<any[]>([])
  const [f, setF] = useState<any>({ decisao: d.prioridade ? 'APROVADA_PLANEJAMENTO' : 'AGUARDANDO_INFORMACOES', parecer: '', destino: 'sustentacao',
    projeto_id: '', duplicada_de_id: d.similares?.[0]?.id ?? '', novo_tipo: '', prazo_compromisso: '',
    novo: { nome: d.titulo, objetivo: d.descricao, metodo: 'SCRUM', previsao_fim: '' } })
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  useEffect(() => {
    api<any[]>(`${B}/tipos`).then(setTipos).catch(() => undefined)
    api<any[]>(`${B}/projetos?ativos=true`).then(setProjetos).catch(() => setProjetos([]))
  }, [])
  const comDestino = ['APROVADA_PLANEJAMENTO', 'APROVADA_ESTUDO'].includes(f.decisao)
  const aprova = pode('TIP_APROVACAO', 'aprovar')
  const escolhido = projetos.find(p => String(p.id) === String(f.projeto_id))
  const vaiProjeto = ((comDestino && f.destino !== 'sustentacao') || f.decisao === 'VINCULADA')
    && !(f.destino !== 'novo' && escolhido?.categoria === 'SUSTENTACAO')
  const pedeAprovacao = vaiProjeto && !aprova
  const enviar = async () => {
    setErro('')
    const corpo: any = { decisao: f.decisao, parecer: textoOuNulo(f.parecer), prazo_compromisso: f.prazo_compromisso || null }
    if (comDestino) {
      if (f.destino === 'projeto') corpo.projeto_id = idOuNulo(f.projeto_id)
      else if (f.destino === 'novo') corpo.novo_projeto = { ...f.novo, previsao_fim: f.novo.previsao_fim || null }
      else if (f.decisao === 'APROVADA_PLANEJAMENTO') corpo.sustentacao = true
    }
    if (f.decisao === 'VINCULADA') corpo.projeto_id = idOuNulo(f.projeto_id)
    if (f.decisao === 'DUPLICADA') corpo.duplicada_de_id = idOuNulo(f.duplicada_de_id)
    if (f.decisao === 'TRANSFORMADA') corpo.novo_tipo = f.novo_tipo
    try { await api(`${B}/demandas/${d.id}/decidir`, { method: 'POST', body: corpo }); onFeito() } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={`Decisão da triagem — ${d.numero}`} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    {!d.prioridade && <div className="aviso">Classifique a prioridade antes de aprovar ou vincular.</div>}
    <div className="ti-decisoes">{Object.entries(DECISOES).map(([k, t]) =>
      <button key={k} type="button" className={`chip${f.decisao === k ? ' on' : ''}`} onClick={() => set('decisao', k)}>{t}</button>)}</div>
    <div className="form">
      {comDestino && <>
        <label className="span2">Destino<select value={f.destino} onChange={e => set('destino', e.target.value)}>
          <option value="sustentacao">Fluxo contínuo (Kanban de sustentação)</option>
          <option value="projeto" disabled={!projetos.length}>Projeto existente</option>
          <option value="novo" disabled={aprova && !pode('TIP_PORTFOLIO', 'incluir')}>Projeto novo</option></select></label>
        {f.destino === 'projeto' && <label className="span2">Projeto<select value={f.projeto_id} onChange={e => set('projeto_id', e.target.value)}>
          <option value="">Escolha…</option>{projetos.map(p => <option key={p.id} value={p.id}>{p.codigo} — {p.nome}</option>)}</select></label>}
        {f.destino === 'novo' && <>
          <label className="span2">Nome do projeto<input value={f.novo.nome} onChange={e => set('novo', { ...f.novo, nome: e.target.value })} /></label>
          <label className="span2">Objetivo<textarea rows={2} value={f.novo.objetivo} onChange={e => set('novo', { ...f.novo, objetivo: e.target.value })} /></label>
          <label>Método<select value={f.novo.metodo} onChange={e => set('novo', { ...f.novo, metodo: e.target.value })}>
            <option value="SCRUM">Scrum (sprints)</option><option value="KANBAN">Kanban (fluxo contínuo)</option><option value="HIBRIDO">Híbrido</option></select></label>
          <label>Previsão de fim<input type="date" value={f.novo.previsao_fim} onChange={e => set('novo', { ...f.novo, previsao_fim: e.target.value })} /></label>
        </>}
        {f.decisao === 'APROVADA_PLANEJAMENTO' && <label>Data assumida com o solicitante<input type="date" value={f.prazo_compromisso}
          onChange={e => set('prazo_compromisso', e.target.value)} /></label>}
      </>}
      {f.decisao === 'VINCULADA' && <label className="span2">Projeto<select value={f.projeto_id} onChange={e => set('projeto_id', e.target.value)}>
        <option value="">Escolha…</option>{projetos.map(p => <option key={p.id} value={p.id}>{p.codigo} — {p.nome}</option>)}</select></label>}
      {f.decisao === 'DUPLICADA' && <label className="span2">Original<select value={f.duplicada_de_id} onChange={e => set('duplicada_de_id', e.target.value)}>
        <option value="">Escolha…</option>{(d.similares ?? []).map((x: any) => <option key={x.id} value={x.id}>{x.numero} — {x.titulo}
          ({Math.round(x.similaridade * 100)}% parecida)</option>)}</select>
        <small className="muted">Quem pediu passa a acompanhar a original.</small></label>}
      {f.decisao === 'TRANSFORMADA' && <label className="span2">Novo tipo<select value={f.novo_tipo} onChange={e => set('novo_tipo', e.target.value)}>
        <option value="">Escolha…</option>{tipos.filter(t => t.codigo !== d.tipo_codigo).map(t => <option key={t.codigo} value={t.codigo}>{t.nome}</option>)}</select></label>}
      <label className="span2">Parecer para o solicitante{['AGUARDANDO_INFORMACOES', 'DEVOLVIDA', 'REJEITADA'].includes(f.decisao) && ' (obrigatório)'}
        <textarea rows={3} value={f.parecer} onChange={e => set('parecer', e.target.value)} /></label>
    </div>
    {pedeAprovacao && <div className="aviso">Projeto quem aprova é o gestor de TI: a decisão vai para ele como recomendação e
      é aplicada assim que ele aprovar. Correção no fluxo contínuo (Kanban de sustentação) não precisa dessa aprovação.</div>}
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={enviar}>
      {pedeAprovacao ? 'Enviar ao gestor de TI' : 'Registrar decisão'}</button></div>
  </Modal>
}

function Confirmar({ d, onFechar, onFeito }: { d: any; onFechar: () => void; onFeito: () => void }) {
  const [resolveu, setResolveu] = useState<boolean | null>(null)
  const [nota, setNota] = useState(0)
  const [comentario, setComentario] = useState('')
  const [erro, setErro] = useState('')
  const enviar = async () => {
    setErro('')
    try {
      await api(`${B}/demandas/${d.id}/confirmar`, { method: 'POST', body: { resolveu, satisfacao: nota || null, comentario: textoOuNulo(comentario) } })
      onFeito()
    } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo="A entrega resolveu?" onFechar={onFechar} estreito>
    {erro && <div className="erro">{erro}</div>}
    <div className="botoes"><button className={resolveu === true ? 'primario' : ''} onClick={() => setResolveu(true)}>Sim, resolveu</button>
      <button className={resolveu === false ? 'primario' : ''} onClick={() => setResolveu(false)}>Não resolveu</button></div>
    <div className="form">
      <label className="span2">Como foi o atendimento?<div className="ti-estrelas">{[1, 2, 3, 4, 5].map(n =>
        <button key={n} type="button" className={`chip${nota >= n ? ' on' : ''}`} onClick={() => setNota(n)} aria-label={`${n} de 5`}>{n}</button>)}</div></label>
      <label className="span2">Comentário{resolveu === false && ' (conte o que ainda não ficou resolvido)'}
        <textarea rows={3} value={comentario} onChange={e => setComentario(e.target.value)} /></label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Depois</button>
      <button className="primario" disabled={resolveu === null} onClick={enviar}>Enviar</button></div>
  </Modal>
}

export function DemandaDetalhe() {
  const { id } = useParams()
  const { pode, me } = useAuth()
  const [d, setD] = useState<any>(null)
  const [janela, setJanela] = useState<'' | 'classificar' | 'avaliar' | 'decidir' | 'confirmar' | 'complementar'>('')
  const [comp, setComp] = useState<any>({})
  const carregar = useCallback(() => { api(`${B}/demandas/${id}`).then(setD).catch(e => setErro(e.message)) }, [id])
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  if (!d) return <><Mensagens /><div className="carregando">Carregando…</div></>
  const minha = d.solicitante_id === me.usuario.id
  const setor = pode('TIP_DEMANDAS', 'ver_todas') || pode('TIP_TRIAGEM', 'triar')
  const triar = pode('TIP_TRIAGEM', 'triar')
  const aprova = pode('TIP_APROVACAO', 'aprovar')
  const aprovacao = async (aprovado: boolean) => {
    const parecer = aprovado ? await pedirTexto('Comentário da aprovação (opcional)') : await pedirTexto('Por que não aprova? (volta para a triagem)')
    if (!aprovado && !parecer) return
    post('aprovacao', { aprovado, parecer: parecer || null }, aprovado ? 'Aprovada: a decisão da triagem foi aplicada.' : 'Devolvida à triagem.')
  }
  const post = (acao: string, body: any = {}, ok = '') => executar(() => api(`${B}/demandas/${d.id}/${acao}`, { method: 'POST', body }), ok)
  const pedir = async (acao: string, pergunta: string, campo = 'texto', ok = '') => {
    const t = await pedirTexto(pergunta)
    if (t) post(acao, { [campo]: t }, ok)
  }
  const gestor = async (aprovado: boolean) => {
    const parecer = aprovado ? '' : await pedirTexto('Motivo da recusa (o solicitante vai ler)')
    if (!aprovado && !parecer) return
    post('gestor', { aprovado, parecer: parecer || null }, aprovado ? 'Aprovada: seguiu para a triagem.' : 'Recusada.')
  }
  const cancelar = async () => {
    if (!(await confirmar(`Cancelar a demanda ${d.numero}?`))) return
    const motivo = await pedirTexto('Motivo (opcional)')
    post('cancelar', { motivo: motivo || null }, 'Demanda cancelada.')
  }
  const defeito = async () => {
    const titulo = await pedirTexto('Em uma frase, o que está errado?')
    if (!titulo) return
    const descricao = await pedirTexto('Descreva como acontece (passo a passo)')
    if (descricao) post('defeito', { titulo, descricao }, 'Defeito registrado para o setor.')
  }
  const aberta = !FECHADAS.includes(d.status)
  return <>
    <div className="topo"><h1>{d.numero} — {d.titulo}</h1>
      <div className="botoes">
        {d.status === 'AGUARDANDO_GESTOR' && pode('TIP_DEMANDAS', 'gerir_area') && !minha && <>
          <button className="primario" onClick={() => gestor(true)}>Aprovar como gestor</button>
          <button onClick={() => gestor(false)}>Recusar</button></>}
        {triar && d.status === 'AGUARDANDO_TRIAGEM' && <button className="primario" onClick={() => post('assumir', {}, 'Você assumiu a triagem.')}>Assumir triagem</button>}
        {triar && ['AGUARDANDO_TRIAGEM', 'EM_TRIAGEM', 'EM_ESTUDO', 'EM_BACKLOG', 'EM_EXECUCAO'].includes(d.status) &&
          <button onClick={() => setJanela('classificar')}>Classificar</button>}
        {triar && aberta && <button onClick={() => setJanela('avaliar')}>Avaliação técnica</button>}
        {aprova && d.status === 'AGUARDANDO_APROVACAO' && <>
          <button className="primario" onClick={() => aprovacao(true)}>Aprovar projeto</button>
          <button onClick={() => aprovacao(false)}>Devolver à triagem</button></>}
        {triar && ['AGUARDANDO_TRIAGEM', 'EM_TRIAGEM', 'EM_ESTUDO', 'AGUARDANDO_APROVACAO'].includes(d.status) &&
          <button className={d.status === 'AGUARDANDO_APROVACAO' ? '' : 'primario'} onClick={() => setJanela('decidir')}>
            {d.status === 'AGUARDANDO_APROVACAO' ? 'Mudar a decisão' : 'Decidir'}</button>}
        {triar && d.status === 'EM_ESTUDO' && <button onClick={() => pedir('concluir-estudo', 'Conclusão do estudo técnico', 'texto', 'Estudo concluído.')}>Concluir estudo</button>}
        {(minha || setor) && d.status === 'AGUARDANDO_INFORMACOES' &&
          <button className="primario" onClick={() => pedir('responder', 'Sua resposta ao setor', 'texto', 'Resposta enviada.')}>Responder</button>}
        {minha && d.status === 'DEVOLVIDA' && <button className="primario" onClick={() => { setComp({ titulo: d.titulo, descricao: d.descricao,
          resultado_esperado: d.resultado_esperado ?? '', beneficio: d.beneficio ?? '' }); setJanela('complementar') }}>Complementar e reenviar</button>}
        {(minha || me.usuario.admin) && d.status === 'IMPLANTADA' && <button className="primario" onClick={() => setJanela('confirmar')}>Confirmar se resolveu</button>}
        {(minha || setor) && ['IMPLANTADA', 'CONCLUIDA'].includes(d.status) && <button onClick={defeito}>Reportar defeito</button>}
        {(minha || me.usuario.admin) && ANTES_DA_EXECUCAO.includes(d.status) && <button onClick={cancelar}>Cancelar</button>}
        {!minha && <button onClick={() => post('observar', {}, d.observando ? 'Você deixou de acompanhar.' : 'Você passou a acompanhar.')}>
          {d.observando ? 'Deixar de acompanhar' : 'Acompanhar'}</button>}
      </div></div>
    <p><Link to="/ti/portal">← Demandas</Link>{setor && <> · <Link to="/ti/triagem">Central de triagem</Link></>}</p>
    <Mensagens />
    {d.parecer && ['AGUARDANDO_INFORMACOES', 'DEVOLVIDA', 'REJEITADA'].includes(d.status) && <div className="aviso">Parecer do setor: {d.parecer}</div>}
    {d.status === 'AGUARDANDO_APROVACAO' && <div className="aviso">
      {d.pedido_aprovacao ? <>A triagem ({d.pedido_aprovacao_por}) recomenda <b>{d.pedido_aprovacao.resumo}</b>. Falta a aprovação
        do gestor de TI.{d.pedido_aprovacao.parecer && <> Parecer da triagem: “{d.pedido_aprovacao.parecer}”</>}</>
        : 'A triagem recomendou um projeto. Falta a aprovação do gestor de TI.'}</div>}
    {setor && d.status === 'EM_TRIAGEM' && d.parecer_aprovacao_ti && <div className="aviso">
      O gestor de TI ({d.aprovador_ti}) não aprovou: {d.parecer_aprovacao_ti}</div>}
    <div className="grade-dados">
      <div><div className="rotulo">Situação</div><div><Situacao s={d.status} /></div></div>
      <div><div className="rotulo">Tipo</div><div>{d.tipo_nome}{d.fluxo && <span className="muted"> · {d.fluxo.toLowerCase()}</span>}</div></div>
      <div><div className="rotulo">Prioridade</div><div><Prioridade p={d.prioridade} />
        {d.prioridade_sugerida && d.prioridade_sugerida !== d.prioridade && <span className="muted"> · recomendada {PRIORIDADE[d.prioridade_sugerida]}</span>}</div></div>
      <div><div className="rotulo">Criticidade × urgência</div><div>{CRITICIDADE[d.criticidade]} × {URGENCIA[d.urgencia]}</div></div>
      <div><div className="rotulo">Solicitante</div><div>{d.solicitante} · {d.area}{d.departamento && ` · ${d.departamento}`}</div></div>
      <div><div className="rotulo">Triagem</div><div>{d.triador ?? '—'}{d.decisao && <span className="muted"> · {DECISOES[d.decisao] ?? d.decisao}</span>}</div></div>
      <div><div className="rotulo">1ª resposta</div><div>{quando(d.primeira_resposta_em ?? d.prazo_primeira_resposta)} <Sla s={d.sla?.primeira_resposta} /></div></div>
      <div><div className="rotulo">Solução</div><div>{d.prazo_solucao ? quando(d.prazo_solucao) : dataBR(d.prazo_compromisso) || 'Assumida na triagem'} <Sla s={d.sla?.solucao} /></div></div>
      {d.projeto && <div><div className="rotulo">Projeto</div><div>{pode('TIP_PORTFOLIO') ? <Link to={`/ti/projetos/${d.projeto.id}`}>{d.projeto.codigo} — {d.projeto.nome}</Link>
        : `${d.projeto.codigo} — ${d.projeto.nome}`}</div></div>}
      {d.incidente && <div><div className="rotulo">Incidente</div><div>{d.incidente.numero} · {d.incidente.prioridade} · {d.incidente.status}</div></div>}
      {d.gestor_aprovador && <div><div className="rotulo">Gestor da área</div><div>{d.gestor_aprovador} em {dataBR(d.gestor_aprovado_em)}</div></div>}
      {d.aprovador_ti && !['EM_TRIAGEM', 'AGUARDANDO_APROVACAO'].includes(d.status) &&
        <div><div className="rotulo">Gestor de TI</div><div>Aprovou em {dataBR(d.aprovado_ti_em)} · {d.aprovador_ti}</div></div>}
      {d.prazo_desejado && <div><div className="rotulo">Prazo desejado</div><div>{dataBR(d.prazo_desejado)}</div></div>}
      {d.verificacao_prevista && <div><div className="rotulo">Confirmar até</div><div>{dataBR(d.verificacao_prevista)}</div></div>}
      {d.satisfacao && <div><div className="rotulo">Satisfação</div><div>{d.satisfacao}/5</div></div>}
      {d.reaberta_vezes > 0 && <div><div className="rotulo">Reaberta</div><div className="vencido">{d.reaberta_vezes} vez(es)</div></div>}
    </div>
    {[d.duplicada_de && ['Duplicada de', d.duplicada_de], d.transformada_em && ['Virou', d.transformada_em], d.origem && ['Veio de', d.origem]]
      .filter(Boolean).map((x: any) => <p key={x[0]}>{x[0]} <Link to={`/ti/demandas/${x[1].id}`}>{x[1].numero} — {x[1].titulo}</Link></p>)}
    <h3>Descrição</h3><p style={{ whiteSpace: 'pre-wrap' }}>{d.descricao}</p>
    {d.resultado_esperado && <><h3>Resultado esperado</h3><p style={{ whiteSpace: 'pre-wrap' }}>{d.resultado_esperado}</p></>}
    {d.beneficio && <><h3>Benefício</h3><p style={{ whiteSpace: 'pre-wrap' }}>{d.beneficio}</p></>}
    {setor && d.justificativa_prioridade && <><h3>Memória da classificação</h3><p className="muted">{d.justificativa_prioridade}</p></>}
    {setor && d.av_problema_existe !== undefined && PERGUNTAS.some(([k]) => d[k] != null) && <><h3>Avaliação técnica</h3>
      <div className="grade-dados">{PERGUNTAS.filter(([k]) => d[k] != null).map(([k, rot]) =>
        <div key={k}><div className="rotulo">{rot}</div><div>{typeof d[k] === 'boolean' ? (d[k] ? 'Sim' : 'Não') : String(d[k])}</div></div>)}</div></>}
    {setor && d.similares?.length > 0 && <><h3>Parecidas</h3><ul>{d.similares.map((x: any) =>
      <li key={x.id}><Link to={`/ti/demandas/${x.id}`}>{x.numero} — {x.titulo}</Link> <Situacao s={x.status} />
        <span className="muted"> · {Math.round(x.similaridade * 100)}%</span></li>)}</ul></>}
    {d.itens?.length > 0 && <><h3>Entregas</h3><div className="tabela"><table><thead><tr><th>#</th><th>Item</th><th>Tipo</th><th>Situação</th></tr></thead><tbody>
      {d.itens.map((i: any) => <tr key={i.id}><td>{i.id}</td><td>{i.titulo}</td><td>{i.tipo}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table></div></>}
    <h3>Conversa</h3>
    <Conversa lista={d.comentarios} podeInterno={setor} onEnviar={aberta ? async (texto, interno) => {
      await executar(() => api(`${B}/demandas/${d.id}/comentarios`, { method: 'POST', body: { texto, interno } }))
    } : undefined} />
    <h3>Anexos</h3><Anexos entidade="DEMANDA" id={d.id} lista={d.anexos} podeEnviar={aberta} onMudou={carregar} />
    {d.observadores?.length > 0 && <p className="muted">Acompanham: {d.observadores.join(', ')}</p>}
    <h3>Histórico</h3><Historico h={d.historico} />
    {janela === 'classificar' && <Classificar d={d} onFechar={() => setJanela('')} onFeito={() => { setJanela(''); carregar() }} />}
    {janela === 'avaliar' && <Avaliar d={d} onFechar={() => setJanela('')} onFeito={() => { setJanela(''); carregar() }} />}
    {janela === 'decidir' && <Decidir d={d} onFechar={() => setJanela('')} onFeito={() => { setJanela(''); carregar() }} />}
    {janela === 'confirmar' && <Confirmar d={d} onFechar={() => setJanela('')} onFeito={() => { setJanela(''); carregar() }} />}
    {janela === 'complementar' && <Modal titulo="Complementar a demanda" onFechar={() => setJanela('')}>
      <div className="form">
        <label className="span2">Título<input value={comp.titulo} onChange={e => setComp({ ...comp, titulo: e.target.value })} /></label>
        <label className="span2">Descrição<textarea rows={4} value={comp.descricao} onChange={e => setComp({ ...comp, descricao: e.target.value })} /></label>
        <label className="span2">Resultado esperado<textarea rows={2} value={comp.resultado_esperado} onChange={e => setComp({ ...comp, resultado_esperado: e.target.value })} /></label>
        <label className="span2">Benefício<textarea rows={2} value={comp.beneficio} onChange={e => setComp({ ...comp, beneficio: e.target.value })} /></label>
      </div>
      <div className="botoes"><button onClick={() => setJanela('')}>Cancelar</button>
        <button className="primario" onClick={async () => {
          const ok = await executar(() => api(`${B}/demandas/${d.id}/complementar`, { method: 'PUT', body: { ...comp,
            resultado_esperado: textoOuNulo(comp.resultado_esperado), beneficio: textoOuNulo(comp.beneficio) } }), 'Reenviada para a triagem.')
          if (ok) setJanela('')
        }}>Reenviar</button></div>
    </Modal>}
  </>
}

// ---- Central de triagem ------------------------------------------------------------------------------------------

export function TriagemTI() {
  const nav = useNavigate()
  const [lista, setLista] = useState<any[]>([])
  const [filtro, setFiltro] = useState('')
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`${B}/triagem`).then(setLista).catch(e => setErro(e.message)) }, [])
  const grupos = useMemo(() => {
    const c: Record<string, number> = {}
    lista.forEach(d => { c[d.status] = (c[d.status] ?? 0) + 1 })
    return c
  }, [lista])
  const vis = filtro ? lista.filter(d => d.status === filtro) : lista
  return <>
    <div className="topo"><h1>Central de triagem</h1></div>
    <p className="muted">Análise técnica de cada pedido: o problema existe? já há sistema? corrigir ou construir? integrações, custo, riscos
      e benefício. Termina em uma das 8 decisões. Ordenada pelo prazo da primeira resposta.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="chips"><button className={`chip${!filtro ? ' on' : ''}`} onClick={() => setFiltro('')}>Todas ({lista.length})</button>
      {Object.entries(grupos).map(([s, n]) => <button key={s} className={`chip${filtro === s ? ' on' : ''}`} onClick={() => setFiltro(s)}>{SITUACAO[s] ?? s} ({n})</button>)}</div>
    <div className="tabela"><table><thead><tr><th>Número</th><th>Título</th><th>Tipo</th><th>Solicitante</th><th>Criticidade × urgência</th>
      <th>Recomendação</th><th>Situação</th><th>1ª resposta</th><th className="num">Parecidas</th></tr></thead><tbody>
      {vis.map(d => <tr key={d.id} className="clicavel" onClick={() => nav(`/ti/demandas/${d.id}`)}>
        <td>{d.numero}</td><td>{d.titulo}</td><td>{d.tipo_nome}</td><td>{d.solicitante}<div className="muted">{d.departamento ?? d.area}</div></td>
        <td>{CRITICIDADE[d.criticidade]} × {URGENCIA[d.urgencia]}</td>
        <td><Prioridade p={d.prioridade ?? d.recomendacao?.prioridade} />{!d.prioridade && <span className="muted"> · sugerida</span>}</td>
        <td><Situacao s={d.status} /></td><td>{quando(d.prazo_primeira_resposta)} <Sla s={d.sla?.primeira_resposta} /></td>
        <td className={`num${d.possiveis_duplicadas ? ' vencido' : ''}`}>{d.possiveis_duplicadas || ''}</td></tr>)}
    </tbody></table>{!vis.length && <div className="vazio">Nada esperando triagem.</div>}</div>
  </>
}

// ---- Aprovações do gestor de TI ----------------------------------------------------------------------------------

export function AprovacoesTI() {
  const nav = useNavigate()
  const [dados, setDados] = useState<any>(null)
  const carregar = useCallback(() => { api(`${B}/aprovacoes`).then(setDados).catch(e => setErro(e.message)) }, [])
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const demanda = async (d: any, aprovado: boolean) => {
    const parecer = aprovado ? await pedirTexto('Comentário da aprovação (opcional)') : await pedirTexto('Por que não aprova? (volta para a triagem)')
    if (!aprovado && !parecer) return
    executar(() => api(`${B}/demandas/${d.id}/aprovacao`, { method: 'POST', body: { aprovado, parecer: parecer || null } }),
      aprovado ? `${d.numero} aprovada.` : `${d.numero} devolvida à triagem.`)
  }
  const projeto = async (p: any) => {
    const motivo = await pedirTexto(`Comentário da aprovação de ${p.codigo} (opcional)`)
    executar(() => api(`${B}/projetos/${p.id}/aprovar`, { method: 'POST', body: { motivo: motivo || null } }), `${p.codigo} aprovado.`)
  }
  if (!dados) return <><Mensagens /><div className="carregando">Carregando…</div></>
  const podeAprovar = dados.pode_aprovar
  return <>
    <div className="topo"><h1>Aprovações do gestor de TI</h1></div>
    <p className="muted">Quem aprova projeto é o gestor de TI. Aqui ficam as demandas que a triagem recomendou para um projeto
      (novo ou existente) e os projetos propostos no portfólio. Correção e melhoria no fluxo contínuo seguem direto com a equipe.</p>
    <p className="muted">Quem aprova hoje: {dados.aprovadores.length ? dados.aprovadores.join(', ') : 'ninguém com perfil'} (e os
      administradores). Para promover ou tirar alguém, dê ou remova o perfil "Aprovador de projetos" ou "Gestor de TI" em
      Segurança → Perfis; vale na hora.</p>
    <Mensagens />
    <h3>Demandas recomendadas para projeto ({dados.demandas.length})</h3>
    <div className="tabela"><table><thead><tr><th>Número</th><th>Título</th><th>Solicitante</th><th>Prioridade</th>
      <th>Recomendação da triagem</th><th>Custo estimado</th>{podeAprovar && <th></th>}</tr></thead><tbody>
      {dados.demandas.map((d: any) => <tr key={d.id}>
        <td><Link to={`/ti/demandas/${d.id}`}>{d.numero}</Link></td><td style={{ whiteSpace: 'normal' }}>{d.titulo}</td>
        <td>{d.solicitante}<div className="muted">{d.departamento ?? d.area}</div></td><td><Prioridade p={d.prioridade} /></td>
        <td style={{ whiteSpace: 'normal', minWidth: 240 }}>{d.pedido_aprovacao?.resumo}<div className="muted">{d.pedido_aprovacao_por}{d.pedido_aprovacao?.parecer && ` — ${d.pedido_aprovacao.parecer}`}</div></td>
        <td>{d.av_custo_horas != null ? `${d.av_custo_horas} h` : '—'}</td>
        {podeAprovar && <td><div className="botoes"><button className="primario" onClick={() => demanda(d, true)}>Aprovar</button>
          <button onClick={() => demanda(d, false)}>Devolver</button></div></td>}</tr>)}
    </tbody></table>{!dados.demandas.length && <div className="vazio">Nenhuma demanda esperando aprovação.</div>}</div>
    <h3>Projetos propostos ({dados.projetos.length})</h3>
    <div className="tabela"><table><thead><tr><th>Projeto</th><th>Objetivo</th><th>Método</th><th>Responsável</th><th>Previsão</th>
      <th className="num">Orçamento (h)</th>{podeAprovar && <th></th>}</tr></thead><tbody>
      {dados.projetos.map((p: any) => <tr key={p.id}>
        <td className="clicavel" onClick={() => nav(`/ti/projetos/${p.id}`)}>{p.codigo} — {p.nome}</td><td style={{ whiteSpace: 'normal' }}>{p.objetivo}</td>
        <td>{p.metodo}</td><td>{p.responsavel ?? '—'}</td><td>{dataBR(p.previsao_fim) || '—'}</td>
        <td className="num">{p.orcamento_horas ?? '—'}</td>
        {podeAprovar && <td><button className="primario" onClick={() => projeto(p)}>Aprovar</button></td>}</tr>)}
    </tbody></table>{!dados.projetos.length && <div className="vazio">Nenhum projeto esperando aprovação.</div>}</div>
  </>
}

// ---- Homologação -------------------------------------------------------------------------------------------------

export function HomologacoesTI() {
  const [lista, setLista] = useState<any[]>([])
  const carregar = useCallback(() => { api<any[]>(`${B}/homologacoes`).then(setLista).catch(e => setErro(e.message)) }, [])
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const decidir = async (i: any, aprovado: boolean) => {
    const parecer = aprovado ? '' : await pedirTexto('O que falta? (volta para o desenvolvimento)')
    if (!aprovado && !parecer) return
    if (aprovado && !(await confirmar(`Aceitar a entrega "${i.titulo}"?`))) return
    executar(() => api(`${B}/itens/${i.id}/homologar`, { method: 'POST', body: { aprovado, parecer: parecer || null } }),
      aprovado ? 'Entrega aceita: segue para publicação.' : 'Devolvido ao desenvolvimento.')
  }
  return <>
    <div className="topo"><h1>Homologar entregas</h1></div>
    <p className="muted">Teste a entrega no ambiente de homologação e confira os critérios de aceite. Aceite ou devolva dizendo o que falta.
      Quem desenvolveu não homologa a própria entrega.</p>
    <Mensagens />
    {lista.map(i => <div key={i.id} className="card ti-homologar">
      <div className="topo"><h3>{i.titulo}</h3><span className="muted">{i.projeto} · {i.demanda ?? 'sem demanda'}{i.para_mim && ' · você pediu'}</span></div>
      {i.descricao && <p style={{ whiteSpace: 'pre-wrap' }}>{i.descricao}</p>}
      <div className="rotulo">Critérios de aceite</div><p style={{ whiteSpace: 'pre-wrap' }}>{i.criterios_aceite}</p>
      <p className="muted">Desenvolvido por {i.responsavel ?? '—'}</p>
      {i.pode_aceitar ? <div className="botoes"><button className="primario" onClick={() => decidir(i, true)}>Aceitar</button>
        <button onClick={() => decidir(i, false)}>Devolver</button></div> : <p className="muted">Você desenvolveu este item.</p>}
    </div>)}
    {!lista.length && <div className="vazio">Nenhuma entrega esperando a sua homologação.</div>}
  </>
}

// ---- Base de conhecimento ----------------------------------------------------------------------------------------

const CATEGORIAS_KB: Record<string, string> = { SOLUCAO: 'Solução', PROCEDIMENTO: 'Procedimento', COMO_USAR: 'Como usar', ERRO_CONHECIDO: 'Erro conhecido' }

function FormArtigo({ artigo, onFechar, onSalvo }: { artigo?: any; onFechar: () => void; onSalvo: (id: number) => void }) {
  const [f, setF] = useState<any>(artigo ?? { titulo: '', categoria: 'SOLUCAO', sintomas: '', causa: '', solucao: '', tags: '', publico: false })
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  const salvar = async () => {
    setErro('')
    const corpo = { titulo: f.titulo, categoria: f.categoria, sintomas: textoOuNulo(f.sintomas), causa: textoOuNulo(f.causa), solucao: f.solucao,
      tags: textoOuNulo(f.tags), publico: !!f.publico, produto_id: f.produto_id ?? null, problema_id: f.problema_id ?? null, demanda_id: f.demanda_id ?? null }
    try {
      const a = await api(artigo ? `${B}/artigos/${artigo.id}` : `${B}/artigos`, { method: artigo ? 'PUT' : 'POST', body: corpo })
      onSalvo(a.id)
    } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={artigo ? `Editar ${artigo.codigo}` : 'Novo artigo'} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label className="span2">Título<input value={f.titulo} onChange={e => set('titulo', e.target.value)} maxLength={150} /></label>
      <label>Categoria<select value={f.categoria} onChange={e => set('categoria', e.target.value)}>
        {Object.entries(CATEGORIAS_KB).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label>Palavras-chave<input value={f.tags ?? ''} onChange={e => set('tags', e.target.value)} maxLength={200} /></label>
      <label className="span2">Sintomas<textarea rows={2} value={f.sintomas ?? ''} onChange={e => set('sintomas', e.target.value)} /></label>
      <label className="span2">Causa<textarea rows={2} value={f.causa ?? ''} onChange={e => set('causa', e.target.value)} /></label>
      <label className="span2">Solução<textarea rows={6} value={f.solucao} onChange={e => set('solucao', e.target.value)} /></label>
      <label className="check"><input type="checkbox" checked={!!f.publico} onChange={e => set('publico', e.target.checked)} /> Visível para todos no portal</label>
    </div>
    <p className="muted">Nada de senha, dado pessoal ou trecho de código sensível no artigo.</p>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button>
      <button className="primario" disabled={f.titulo.trim().length < 5 || f.solucao.trim().length < 5} onClick={salvar}>Salvar</button></div>
  </Modal>
}

export function ConhecimentoTI() {
  const { pode } = useAuth()
  const [q, setQ] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [aberto, setAberto] = useState<any>(null)
  const [form, setForm] = useState<'' | 'novo' | 'editar'>('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/artigos${q ? `?q=${encodeURIComponent(q)}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [q])
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`${B}/artigos/${id}`).then(setAberto).catch(e => setErro(e.message))
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('artigo')
    if (id) abrir(Number(id))
  }, [])
  const status = (s: string) => executar(() => api(`${B}/artigos/${aberto.id}/status`, { method: 'POST', body: { status: s } }).then(() => abrir(aberto.id)),
    s === 'PUBLICADO' ? 'Artigo publicado.' : 'Situação alterada.')
  return <>
    <div className="topo"><h1>Base de conhecimento</h1>
      {pode('TIP_CONHECIMENTO', 'incluir') && <button className="primario" onClick={() => setForm('novo')}>Novo artigo</button>}</div>
    <p className="muted">Soluções, procedimentos e erros conhecidos. O portal sugere estes artigos antes de abrir uma demanda.</p>
    <Mensagens />
    <div className="filtros"><label>Buscar<input value={q} onChange={e => setQ(e.target.value)} placeholder="Sintoma, sistema, palavra-chave" /></label></div>
    <div className="tabela"><table><thead><tr><th>Código</th><th>Título</th><th>Categoria</th><th>Situação</th><th className="num">Útil</th></tr></thead><tbody>
      {lista.map(a => <tr key={a.id} className="clicavel" onClick={() => abrir(a.id)}><td>{a.codigo}</td><td>{a.titulo}</td>
        <td>{CATEGORIAS_KB[a.categoria]}</td><td><Situacao s={a.status} />{a.publico && <span className="muted"> · público</span>}</td>
        <td className="num">{a.util_sim} / {a.util_sim + a.util_nao}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum artigo.</div>}</div>
    {aberto && <Modal titulo={`${aberto.codigo} — ${aberto.titulo}`} onFechar={() => setAberto(null)} gaveta largo protegido={false}>
      <p><Situacao s={aberto.status} /> · {CATEGORIAS_KB[aberto.categoria]} · por {aberto.autor}</p>
      {aberto.sintomas && <><h3>Sintomas</h3><p style={{ whiteSpace: 'pre-wrap' }}>{aberto.sintomas}</p></>}
      {aberto.causa && <><h3>Causa</h3><p style={{ whiteSpace: 'pre-wrap' }}>{aberto.causa}</p></>}
      <h3>Solução</h3><p style={{ whiteSpace: 'pre-wrap' }}>{aberto.solucao}</p>
      <h3>Anexos</h3><Anexos entidade="ARTIGO" id={aberto.id} lista={aberto.anexos} podeEnviar={pode('TIP_CONHECIMENTO', 'alterar')} onMudou={() => abrir(aberto.id)} />
      <div className="botoes">
        <button onClick={() => executar(() => api(`${B}/artigos/${aberto.id}/util`, { method: 'POST', body: { util: true } }), 'Obrigado!')}>Isto ajudou</button>
        <button onClick={() => executar(() => api(`${B}/artigos/${aberto.id}/util`, { method: 'POST', body: { util: false } }), 'Obrigado pelo retorno.')}>Não ajudou</button>
        {pode('TIP_CONHECIMENTO', 'alterar') && <button onClick={() => setForm('editar')}>Editar</button>}
        {pode('TIP_CONHECIMENTO', 'publicar') && aberto.status !== 'PUBLICADO' && <button className="primario" onClick={() => status('PUBLICADO')}>Publicar</button>}
        {pode('TIP_CONHECIMENTO', 'publicar') && aberto.status === 'PUBLICADO' && <button onClick={() => status('ARQUIVADO')}>Arquivar</button>}
      </div>
    </Modal>}
    {form && <FormArtigo artigo={form === 'editar' ? aberto : undefined} onFechar={() => setForm('')}
      onSalvo={id => { setForm(''); carregar(); abrir(id) }} />}
  </>
}

// ---- Incidentes e problemas -------------------------------------------------------------------------------------

export function IncidentesTI() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [marcados, setMarcados] = useState<number[]>([])
  const [form, setForm] = useState<any>(null)
  const carregar = useCallback(() => { api<any[]>(`${B}/incidentes`).then(setLista).catch(e => setErro(e.message)) }, [])
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const alternar = (id: number) => setMarcados(m => m.includes(id) ? m.filter(x => x !== id) : [...m, id])
  return <>
    <div className="topo"><h1>Incidentes e problemas</h1>
      {pode('TIP_TRIAGEM', 'triar') && <button className="primario" disabled={!marcados.length}
        onClick={() => setForm({ titulo: '', causa_raiz: '', solucao_contorno: '' })}>Agrupar em problema ({marcados.length})</button>}</div>
    <p className="muted">Incidente é a interrupção que precisa voltar a funcionar já. Quando vários incidentes têm a mesma causa, viram um
      problema, que é tratado na raiz (no ITSM da administração técnica).</p>
    <Mensagens />
    <div className="tabela"><table><thead><tr><th /><th>Incidente</th><th>Título</th><th>Prioridade</th><th>Situação</th><th>Prazo</th><th>Demanda</th><th>Problema</th></tr></thead><tbody>
      {lista.map(i => <tr key={i.id}><td><input type="checkbox" aria-label="Marcar" checked={marcados.includes(i.id)} disabled={!!i.problema}
        onChange={() => alternar(i.id)} /></td><td>{i.numero}</td><td>{i.titulo}</td><td>{i.prioridade}</td><td>{i.status}</td>
        <td>{quando(i.prazo)}</td><td><Link to={`/ti/demandas/${i.demanda_id}`}>{i.demanda}</Link></td>
        <td>{i.problema ? `${i.problema.numero} (${i.problema.status.toLowerCase().replace(/_/g, ' ')})` : '—'}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum incidente aberto pelo portal.</div>}</div>
    {form && <Modal titulo="Novo problema" onFechar={() => setForm(null)}>
      <div className="form">
        <label className="span2">Título<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
        <label className="span2">Causa raiz (se já conhecida)<textarea rows={2} value={form.causa_raiz} onChange={e => setForm({ ...form, causa_raiz: e.target.value })} /></label>
        <label className="span2">Solução de contorno<textarea rows={2} value={form.solucao_contorno} onChange={e => setForm({ ...form, solucao_contorno: e.target.value })} /></label>
      </div>
      <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button>
        <button className="primario" disabled={form.titulo.trim().length < 5} onClick={async () => {
          const ok = await executar(() => api(`${B}/problemas`, { method: 'POST', body: { titulo: form.titulo, incidente_ids: marcados,
            causa_raiz: textoOuNulo(form.causa_raiz), solucao_contorno: textoOuNulo(form.solucao_contorno) } }), 'Problema registrado.')
          if (ok) { setForm(null); setMarcados([]) }
        }}>Criar problema</button></div>
    </Modal>}
  </>
}
