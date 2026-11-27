import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, brl, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** IJP Intelligence: compromissos e dependências, simulador de impactos, radar de riscos, promessa CTP, mineração
 *  de processos, configurador técnico multimarcas e passaporte digital do produto. */
const I = '/inteligencia'
const dt = (v?: string | null) => (v ? new Date(v).toLocaleString('pt-BR') : '—')

function useMsg() {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async (fn: () => Promise<any>, msg = 'Feito.', depois?: () => void) => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); depois?.(); return r ?? true } catch (e: any) { setErro(e.message); return false }
  }
  return { exec, Avisos: () => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}</> }
}

export default function Inteligencia() {
  const { pode } = useAuth()
  const abas: [string, string, string][] = [['compromissos', 'Compromissos', 'INT_COMPROMISSOS'], ['simulacoes', 'Simulador de impactos', 'INT_COMPROMISSOS'],
    ['riscos', 'Radar de riscos', 'INT_RISCOS'], ['promessas', 'Promessa ATP/CTP', 'INT_PROMESSAS'], ['mineracao', 'Mineração de processos', 'INT_MINERACAO'],
    ['configurador', 'Configurador multimarcas', 'INT_CONFIGURADOR'], ['passaportes', 'Passaporte digital', 'INT_PASSAPORTE']]
  const visiveis = abas.filter(a => pode(a[2], 'consultar'))
  const [aba, setAba] = useState(visiveis[0]?.[0] ?? 'compromissos')
  return <>
    <div className="topo"><h1>IJP Intelligence</h1></div>
    <div className="abas">{visiveis.map(([k, v]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{v}</button>)}</div>
    {aba === 'compromissos' && <Compromissos />}
    {aba === 'simulacoes' && <Simulacoes />}
    {aba === 'riscos' && <Riscos />}
    {aba === 'promessas' && <Promessas />}
    {aba === 'mineracao' && <Mineracao />}
    {aba === 'configurador' && <Configurador />}
    {aba === 'passaportes' && <Passaportes />}
  </>
}

function useDossies() {
  const [d, setD] = useState<any[]>([])
  useEffect(() => { api<any>('/comercial/dossies').then(r => setD(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setD([])) }, [])
  return d
}

function Compromissos() {
  const { exec, Avisos } = useMsg()
  const dossies = useDossies()
  const [dossie, setDossie] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [saude, setSaude] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const [dep, setDep] = useState<any | null>(null)
  const [acao, setAcao] = useState<any | null>(null)
  const carregar = useCallback(() => {
    if (!dossie) return
    api<any[]>(`${I}/compromissos?dossie_id=${dossie}`).then(setLista).catch(() => setLista([]))
    api<any>(`${I}/dossies/${dossie}/saude`).then(setSaude).catch(() => setSaude(null))
  }, [dossie])
  useEffect(carregar, [carregar])
  const nome = (id: number) => lista.find(c => c.id === id)?.descricao?.slice(0, 40) ?? `#${id}`
  return <>
    <Avisos />
    <div className="filtros"><label>Dossiê<select value={dossie} onChange={e => setDossie(e.target.value)}><option value="">Selecione</option>
      {dossies.map((d: any) => <option key={d.id} value={d.id}>{d.codigo} · {d.nome_projeto ?? d.projeto}</option>)}</select></label>
      {dossie && <><button className="primario" onClick={() => setNovo({ tipo: 'ENTREGA', descricao: '', area_responsavel: '', prazo: '', criticidade: 'MEDIA', regra_cumprimento: 'EVIDENCIA_VALIDADA' })}>Novo compromisso</button>
        <button onClick={() => setDep({ predecessor_id: '', sucessor_id: '', tipo: 'FS', espera_minutos: 0, bloqueante: true, condicao: '' })}>Nova dependência</button></>}</div>
    {saude && <div className="cards"><Kpi rotulo="Saúde do dossiê" valor={rotuloCodigo(saude.saude)} alerta={saude.saude !== 'EM_DIA'} /><Kpi rotulo="Compromissos" valor={saude.compromissos} />
      <Kpi rotulo="Atrasados" valor={saude.atrasados} alerta={saude.atrasados > 0} /><Kpi rotulo="Bloqueados" valor={saude.bloqueados} /></div>}
    {dossie && <table><thead><tr><th>#</th><th>Compromisso</th><th>Tipo</th><th>Área</th><th>Prazo original</th><th>Prazo vigente</th><th>Depende de</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(c => <tr key={c.id}><td>{c.id}</td><td>{c.descricao}{c.evidencia && <div className="muted">evidência: {c.evidencia}</div>}</td><td>{rotuloCodigo(c.tipo)}</td>
        <td>{c.area_responsavel}</td><td>{dt(c.prazo_original)}{c.baselinado && <span className="muted"> (baseline)</span>}</td><td>{dt(c.prazo_vigente)}</td>
        <td>{c.predecessores.map((p: any) => `${nome(p.id)}${p.bloqueante ? '' : ' (aviso)'}`).join('; ') || '—'}</td><td><Situacao s={c.status} /></td>
        <td className="acoes">{c.status === 'PLANEJADO' && <button className="pequeno" onClick={() => exec(() => api(`${I}/compromissos/${c.id}/baselinar`, { body: { versao: c.versao } }), 'Baseline gravado.', carregar)}>Baselinar</button>}
          {['PLANEJADO', 'PENDENTE', 'BLOQUEADO', 'EM_EXECUCAO'].includes(c.status) && <>
            <button className="pequeno" onClick={() => setAcao({ c, tipo: 'reprogramar', novo_prazo: '', justificativa: '', evidencia: '' })}>Reprogramar</button>
            {c.status !== 'EM_EXECUCAO' && <button className="pequeno" onClick={() => exec(() => api(`${I}/compromissos/${c.id}/iniciar`, { body: { versao: c.versao } }), 'Em execução.', carregar)}>Iniciar</button>}
            <button className="pequeno primario" onClick={() => setAcao({ c, tipo: 'concluir', evidencia: '' })}>Concluir</button>
            <button className="pequeno perigo" onClick={() => setAcao({ c, tipo: 'cancelar', justificativa: '' })}>Cancelar</button></>}</td></tr>)}</tbody></table>}
    {novo && <Modal titulo="Novo compromisso" onFechar={() => setNovo(null)}>
      <div className="form">
        <label>Tipo<select value={novo.tipo} onChange={e => setNovo({ ...novo, tipo: e.target.value })}>{['ENTREGA', 'PAGAMENTO', 'REVISAO', 'APROVACAO', 'INSTALACAO'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
        <label>Área responsável<input value={novo.area_responsavel} onChange={e => setNovo({ ...novo, area_responsavel: e.target.value })} /></label>
        <label>Prazo<input type="datetime-local" value={novo.prazo} onChange={e => setNovo({ ...novo, prazo: e.target.value })} /></label>
        <label>Criticidade<select value={novo.criticidade} onChange={e => setNovo({ ...novo, criticidade: e.target.value })}>{['BAIXA', 'MEDIA', 'ALTA', 'CRITICA'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
        <label className="span4">Descrição verificável (o que, e como se comprova)<textarea rows={2} value={novo.descricao} onChange={e => setNovo({ ...novo, descricao: e.target.value })} /></label>
        <label className="span2">Condição de cumprimento<input value={novo.regra_cumprimento} onChange={e => setNovo({ ...novo, regra_cumprimento: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${I}/compromissos`, { body: { ...novo, dossie_id: Number(dossie), prazo: novo.prazo || null } }), 'Compromisso criado.', carregar)) setNovo(null) }}>Criar</button></div>
    </Modal>}
    {dep && <Modal titulo="Nova dependência" onFechar={() => setDep(null)}>
      <div className="form">
        <label className="span2">Predecessor<select value={dep.predecessor_id} onChange={e => setDep({ ...dep, predecessor_id: Number(e.target.value) })}><option value="">—</option>{lista.map(c => <option key={c.id} value={c.id}>{c.descricao.slice(0, 60)}</option>)}</select></label>
        <label className="span2">Sucessor<select value={dep.sucessor_id} onChange={e => setDep({ ...dep, sucessor_id: Number(e.target.value) })}><option value="">—</option>{lista.map(c => <option key={c.id} value={c.id}>{c.descricao.slice(0, 60)}</option>)}</select></label>
        <label>Ligação<select value={dep.tipo} onChange={e => setDep({ ...dep, tipo: e.target.value })}>{['FS', 'SS', 'FF', 'CONDICIONAL'].map(t => <option key={t}>{t}</option>)}</select></label>
        <label>Espera (min)<input type="number" min={0} value={dep.espera_minutos} onChange={e => setDep({ ...dep, espera_minutos: Number(e.target.value) })} /></label>
        <label className="check"><input type="checkbox" checked={dep.bloqueante} onChange={e => setDep({ ...dep, bloqueante: e.target.checked })} />Bloqueante (não só aviso)</label>
        {dep.tipo === 'CONDICIONAL' && <label className="span2">Condição<input value={dep.condicao} onChange={e => setDep({ ...dep, condicao: e.target.value })} /></label>}
      </div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${I}/dependencias`, { body: dep }), 'Dependência criada (grafo versionado).', carregar)) setDep(null) }}>Criar</button></div>
    </Modal>}
    {acao && <Modal titulo={rotuloCodigo(acao.tipo)} onFechar={() => setAcao(null)} estreito>
      {acao.tipo === 'reprogramar' && <label>Novo prazo<input type="datetime-local" value={acao.novo_prazo} onChange={e => setAcao({ ...acao, novo_prazo: e.target.value })} /></label>}
      {acao.tipo !== 'concluir' && <label>Justificativa<textarea rows={2} value={acao.justificativa} onChange={e => setAcao({ ...acao, justificativa: e.target.value })} /></label>}
      {acao.tipo !== 'cancelar' && <label>Evidência (documento/protocolo)<input value={acao.evidencia} onChange={e => setAcao({ ...acao, evidencia: e.target.value })} /></label>}
      <div className="botoes"><button className="primario" onClick={async () => { const { c, tipo, ...d } = acao; if (await exec(() => api(`${I}/compromissos/${c.id}/${tipo}`, { body: { versao: c.versao, ...d, novo_prazo: d.novo_prazo || null } }), 'Registrado.', carregar)) setAcao(null) }}>Confirmar</button></div>
    </Modal>}
  </>
}

function Simulacoes() {
  const { exec, Avisos } = useMsg()
  const dossies = useDossies()
  const [dossie, setDossie] = useState('')
  const [comps, setComps] = useState<any[]>([])
  const [lista, setLista] = useState<any[]>([])
  const [f, setF] = useState<any>({ tipo_mudanca: 'PRAZO', compromisso_id: '', atraso_dias: 5, valor_delta: 0, premissa: '' })
  const [sel, setSel] = useState<any | null>(null)
  const carregar = useCallback(() => {
    if (!dossie) return
    api<any[]>(`${I}/compromissos?dossie_id=${dossie}`).then(setComps).catch(() => setComps([]))
    api<any[]>(`${I}/simulacoes?dossie_id=${dossie}`).then(setLista).catch(() => setLista([]))
  }, [dossie])
  useEffect(carregar, [carregar])
  return <>
    <Avisos />
    <p className="muted">A simulação usa a versão vigente do grafo do dossiê e nunca altera compromissos. Pedir a alteração só registra o pedido.</p>
    <div className="filtros"><label>Dossiê<select value={dossie} onChange={e => setDossie(e.target.value)}><option value="">Selecione</option>
      {dossies.map((d: any) => <option key={d.id} value={d.id}>{d.codigo} · {d.nome_projeto ?? d.projeto}</option>)}</select></label></div>
    {dossie && <div className="form">
      <label>Tipo de mudança<select value={f.tipo_mudanca} onChange={e => setF({ ...f, tipo_mudanca: e.target.value })}>{['PRAZO', 'PRODUTO', 'FORNECEDOR', 'PRECO', 'PAGAMENTO'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
      <label className="span2">Compromisso<select value={f.compromisso_id} onChange={e => setF({ ...f, compromisso_id: Number(e.target.value) })}><option value="">—</option>{comps.map(c => <option key={c.id} value={c.id}>{c.descricao.slice(0, 60)}</option>)}</select></label>
      <label>Atraso (dias)<input type="number" value={f.atraso_dias} onChange={e => setF({ ...f, atraso_dias: Number(e.target.value) })} /></label>
      <label>Variação de valor (R$)<input type="number" value={f.valor_delta} onChange={e => setF({ ...f, valor_delta: Number(e.target.value) })} /></label>
      <label className="span3">Premissa (fonte e confiança)<input value={f.premissa} onChange={e => setF({ ...f, premissa: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => {
        const r = await exec(() => api(`${I}/simulacoes`, { body: { dossie_id: Number(dossie), tipo_mudanca: f.tipo_mudanca,
          alteracoes: [{ compromisso_id: f.compromisso_id || null, atraso_dias: f.atraso_dias, valor_delta: f.valor_delta }],
          premissas: f.premissa ? [{ fonte: f.premissa }] : [] } }), 'Simulação feita (nada gravado).', carregar)
        if (r && r !== true) setSel(r)
      }}>Simular</button></div></div>}
    <table><thead><tr><th>Quando</th><th>Mudança</th><th>Atingidos</th><th>Maior atraso</th><th>Valor</th><th>Qualidade dos dados</th><th>Revisão</th></tr></thead>
      <tbody>{lista.map(s => <tr key={s.id} style={{ cursor: 'pointer' }} onClick={() => setSel(s)}><td>{dt(s.criado_em)}</td><td>{rotuloCodigo(s.tipo_mudanca)}</td>
        <td>{s.resultado.prazo?.compromissos_atingidos}</td><td>{s.resultado.prazo?.maior_atraso_dias} d</td><td>{brl(s.resultado.valor?.delta)}</td>
        <td>{rotuloCodigo(s.qualidade_dados)}</td><td><Situacao s={s.revisao} /></td></tr>)}</tbody></table>
    {sel && <Modal titulo={`Simulação (grafo v${sel.versao_grafo})`} onFechar={() => setSel(null)} largo>
      {sel.restricoes.length > 0 && <div className="erro">{sel.restricoes.map((r: any) => r.mensagem).join('; ')}</div>}
      <table><thead><tr><th>Compromisso</th><th>Prazo atual</th><th>Prazo simulado</th><th>Atraso</th><th>Causa</th></tr></thead>
        <tbody>{sel.documentos_atingidos.map((a: any) => <tr key={a.compromisso_id}><td>{a.descricao}</td><td>{dt(a.prazo_atual)}</td><td>{dt(a.prazo_simulado)}</td><td>{a.atraso_dias} d</td><td>{a.causa}</td></tr>)}</tbody></table>
      {sel.solicitacao_alteracao ? <div className="ok">Pedido de alteração registrado por {sel.solicitacao_alteracao.por}.</div> :
        <div className="botoes"><button onClick={() => exec(() => api(`${I}/simulacoes/${sel.id}/revisao`, { body: { acao: 'DESCARTAR', justificativa: 'Cenário descartado na revisão' } }), 'Descartada.', () => { setSel(null); carregar() })}>Descartar</button>
          <button className="primario" onClick={() => exec(() => api(`${I}/simulacoes/${sel.id}/revisao`, { body: { acao: 'SOLICITAR_ALTERACAO', justificativa: 'Replanejamento a partir da simulação' } }), 'Pedido de alteração registrado.', () => { setSel(null); carregar() })}>Pedir alteração</button></div>}
    </Modal>}
  </>
}

function Riscos() {
  const { exec, Avisos } = useMsg()
  const [lista, setLista] = useState<any[]>([])
  const [acao, setAcao] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(`${I}/riscos`).then(setLista).catch(() => setLista([])) }, [])
  useEffect(carregar, [carregar])
  return <>
    <Avisos />
    <div className="topo"><p className="muted">Riscos detectados a partir dos compromissos (prazo vencido, deslize sobre o baseline, bloqueio) ou registrados manualmente. Probabilidade só com fonte validada.</p>
      <button className="primario" onClick={() => exec(() => api(`${I}/riscos/detectar`, { method: 'POST' }), 'Detecção concluída.', carregar)}>Detectar agora</button></div>
    <div className="cards">{['ABERTO', 'MITIGANDO', 'ACEITO', 'ENCERRADO'].map(s => <Kpi key={s} rotulo={rotuloCodigo(s)} valor={lista.filter(r => r.status === s).length} />)}</div>
    <table><thead><tr><th>Categoria</th><th>Sinais</th><th>Severidade</th><th>Confiança</th><th>Probabilidade</th><th>Ações</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(r => <tr key={r.id}><td>{rotuloCodigo(r.categoria)}{r.automatico && <div className="muted">automático</div>}</td>
        <td>{r.sinais.map((s: any) => `${rotuloCodigo(s.sinal ?? '')}${s.dias != null ? ` (${s.dias} d)` : ''}`).join('; ')}</td><td><Situacao s={r.severidade} /></td>
        <td>{rotuloCodigo(r.confianca)}</td><td>{r.probabilidade ?? 'sem base'}</td>
        <td>{r.acoes.map((a: any, i: number) => <div key={i}>{a.descricao} — {a.responsavel} até {dataBR(a.prazo)}{a.evidencia ? ' ✓' : ''}</div>)}</td><td><Situacao s={r.status} /></td>
        <td className="acoes">{r.status !== 'ENCERRADO' && <>
          <button className="pequeno" onClick={() => setAcao({ r, tipo: 'mitigacao', texto: '', responsavel: '', prazo: hoje(7) })}>Mitigar</button>
          <button className="pequeno" onClick={() => setAcao({ r, tipo: 'probabilidade', probabilidade: 0.5, fonte: '' })}>Probabilidade</button>
          <button className="pequeno" onClick={() => setAcao({ r, tipo: 'aceitar', texto: '' })}>Aceitar</button>
          <button className="pequeno perigo" onClick={() => setAcao({ r, tipo: 'encerrar', texto: '', evidencia: '' })}>Encerrar</button></>}</td></tr>)}</tbody></table>
    {acao && <Modal titulo={rotuloCodigo(acao.tipo)} onFechar={() => setAcao(null)} estreito>
      {acao.tipo === 'mitigacao' && <><label>Responsável<input value={acao.responsavel} onChange={e => setAcao({ ...acao, responsavel: e.target.value })} /></label>
        <label>Prazo<input type="date" value={acao.prazo} onChange={e => setAcao({ ...acao, prazo: e.target.value })} /></label></>}
      {acao.tipo === 'probabilidade' && <><label>Probabilidade (0 a 1)<input type="number" step="0.05" value={acao.probabilidade} onChange={e => setAcao({ ...acao, probabilidade: Number(e.target.value) })} /></label>
        <label>Fonte da validação estatística<input value={acao.fonte} onChange={e => setAcao({ ...acao, fonte: e.target.value })} /></label></>}
      {['mitigacao', 'aceitar', 'encerrar'].includes(acao.tipo) && <label>Descrição / motivo<textarea rows={2} value={acao.texto} onChange={e => setAcao({ ...acao, texto: e.target.value })} /></label>}
      {acao.tipo === 'encerrar' && <label>Evidência<input value={acao.evidencia} onChange={e => setAcao({ ...acao, evidencia: e.target.value })} /></label>}
      <div className="botoes"><button className="primario" onClick={async () => { const { r, tipo, ...d } = acao; if (await exec(() => api(`${I}/riscos/${r.id}/${tipo}`, { body: { versao: r.versao, ...d } }), 'Registrado.', carregar)) setAcao(null) }}>Confirmar</button></div>
    </Modal>}
  </>
}

function Promessas() {
  const { pode } = useAuth()
  const { exec, Avisos } = useMsg()
  const [lista, setLista] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [locais, setLocais] = useState<any[]>([])
  const [f, setF] = useState<any>({ produto_id: '', local_id: '', quantidade: 1, uf_entrega: 'AM', com_instalacao: false })
  const [sel, setSel] = useState<any | null>(null)
  const [motivo, setMotivo] = useState('') // claude-2 — V10-COM-06: motivo que vai no aviso de mudança de prazo ao cliente
  const [avisos, setAvisos] = useState<any[]>([])
  const carregar = useCallback(() => {
    api<any[]>(`${I}/promessas`).then(setLista).catch(() => setLista([]))
    api<any[]>(`${I}/comunicados-prazo`).then(setAvisos).catch(() => setAvisos([]))
  }, [])
  useEffect(() => {
    carregar()
    api<any>('/cadastros/produtos').then(r => setProdutos(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setProdutos([]))
    api<any[]>('/estoque/locais').then(setLocais).catch(() => setLocais([]))
  }, [carregar])
  return <>
    <Avisos />
    <p className="muted">A data é calculada por item: estoque elegível (sem bloqueado/reservado), recebimento só de OC confirmada, capacidade de instalação, transporte por UF e calendário. Cálculo com mais de 24 h não é prometido sem recalcular.</p>
    <div className="form">
      <label className="span2">Produto<select value={f.produto_id} onChange={e => setF({ ...f, produto_id: Number(e.target.value) })}><option value="">—</option>{produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} · {p.descricao}</option>)}</select></label>
      <label>Local<select value={f.local_id} onChange={e => setF({ ...f, local_id: Number(e.target.value) })}><option value="">—</option>{locais.map(l => <option key={l.id} value={l.id}>{l.codigo} · {l.descricao}</option>)}</select></label>
      <label>Quantidade<input type="number" value={f.quantidade} onChange={e => setF({ ...f, quantidade: Number(e.target.value) })} /></label>
      <label>UF de entrega<input value={f.uf_entrega} maxLength={2} onChange={e => setF({ ...f, uf_entrega: e.target.value.toUpperCase() })} /></label>
      <label className="check"><input type="checkbox" checked={f.com_instalacao} onChange={e => setF({ ...f, com_instalacao: e.target.checked })} />Com instalação</label>
      <div className="botoes"><button className="primario" onClick={async () => { const r = await exec(() => api(`${I}/promessas`, { body: f }), 'Calculado.', carregar); if (r && r !== true) setSel(r) }}>Calcular</button></div>
    </div>
    <table><thead><tr><th>#</th><th>Produto</th><th className="num">Qtd.</th><th>Estimada</th><th>Faixa</th><th>Prometida</th><th>Atualizado</th><th></th></tr></thead>
      <tbody>{lista.map(p => <tr key={p.id} style={{ cursor: 'pointer' }} onClick={() => setSel(p)}><td>{p.id}</td><td>{produtos.find(x => x.id === p.produto_id)?.codigo ?? p.produto_id}</td>
        <td className="num">{Number(p.quantidade)}</td><td>{p.data_estimada ? dataBR(p.data_estimada) : 'sem data firme'}</td><td>{p.faixa.minima ? `${dataBR(p.faixa.minima)} a ${dataBR(p.faixa.maxima)}` : '—'}</td>
        <td>{p.data_prometida ? `${dataBR(p.data_prometida)} (v${p.versao_promessa})` : '—'}</td><td>{dt(p.atualizado_em)}{p.calculo_obsoleto && <span className="status ABERTO"> obsoleto</span>}</td><td /></tr>)}</tbody></table>
    <h3>Avisos de mudança de prazo ao cliente</h3>
    <table><thead><tr><th>Promessa</th><th>Antes</th><th>Agora</th><th>Origem e motivo</th><th>Situação</th><th>Resposta do cliente</th></tr></thead>
      <tbody>{avisos.map(a => <tr key={a.id}><td>{a.promessa_id} (v{a.versao_promessa})</td><td>{a.data_anterior ? dataBR(a.data_anterior) : '—'}</td><td>{a.data_nova ? dataBR(a.data_nova) : '—'}</td><td>{a.origem} — {a.motivo}</td>
        <td><Situacao s={a.estado === 'PENDENTE' ? 'PENDENTE' : a.estado === 'DISCORDOU' ? 'NOK' : 'OK'} /> {a.ciencia_em ? dt(a.ciencia_em) : 'sem ciência'}</td><td>{a.resposta ?? '—'}</td></tr>)}</tbody></table>
    {avisos.length === 0 && <p className="muted">Nenhuma mudança de prazo comunicada.</p>}
    {sel && <Modal titulo={`Promessa ${sel.id}`} onFechar={() => setSel(null)} largo>
      <table><tbody>{[['Físico', sel.calculo.fisico], ['Bloqueado', sel.calculo.bloqueado], ['Reservado', sel.calculo.reservado], ['Elegível', sel.calculo.elegivel], ['Falta', sel.calculo.falta],
        ['Base', sel.calculo.base_disponibilidade ?? '—'], ['Transporte (dias úteis)', sel.calculo.transito_dias_uteis], ['Instalação', sel.calculo.instalacao ? `${sel.calculo.instalacao.equipes_dia} equipes/dia · ${dataBR(sel.calculo.instalacao.data_instalacao)}` : '—']]
        .map(([k, v]) => <tr key={k as string}><th>{k}</th><td>{String(v)}</td></tr>)}</tbody></table>
      {sel.calculo.suprimento_confirmado?.length > 0 && <p>Confirmados: {sel.calculo.suprimento_confirmado.map((s: any) => `OC ${s.oc} · ${s.quantidade} em ${dataBR(s.data)}`).join('; ')}</p>}
      {sel.calculo.suprimento_previsto_sem_confirmacao?.length > 0 && <p className="muted">Previstos sem confirmação (só no limite da faixa): {sel.calculo.suprimento_previsto_sem_confirmacao.map((s: any) => `OC ${s.oc}`).join(', ')}</p>}
      {sel.calculo.observacoes?.map((o: string, i: number) => <div key={i} className="aviso">{o}</div>)}
      {sel.alternativas?.length > 0 && <><h4>Alternativas</h4><ul>{sel.alternativas.map((a: any, i: number) => <li key={i}>{a.opcao}{a.prazo ? ` — ${dataBR(a.prazo)}` : ''}{a.quantidade != null ? ` (${a.quantidade})` : ''}</li>)}</ul></>}
      {pode('INT_PROMESSAS', 'aprovar') && <label>Motivo da (nova) data prometida — se já havia data, o cliente recebe aviso com este motivo<input value={motivo} maxLength={300} onChange={e => setMotivo(e.target.value)} /></label>}
      <div className="botoes"><button onClick={async () => { const r = await exec(() => api(`${I}/promessas/${sel.id}/recalcular`, { method: 'POST' }), 'Recalculado.', carregar); if (r && r !== true) setSel(r) }}>Recalcular</button>
        {pode('INT_PROMESSAS', 'aprovar') && <button className="primario" onClick={async () => { const r = await exec(() => api(`${I}/promessas/${sel.id}/aprovar`, { body: { motivo: motivo.trim() || null } }), 'Data prometida aprovada.', carregar); if (r && r !== true) setSel(r) }}>Aprovar promessa</button>}</div>
    </Modal>}
  </>
}

function Mineracao() {
  const [f, setF] = useState({ processo: 'P2P', inicio: hoje(-90), fim: hoje() })
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { setErro(''); api<any>(`${I}/mineracao?processo=${f.processo}&inicio=${f.inicio}&fim=${f.fim}`).then(setD).catch(e => setErro(e.message)) }, [f])
  useEffect(carregar, [carregar])
  return <>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros"><label>Processo<select value={f.processo} onChange={e => setF({ ...f, processo: e.target.value })}><option value="P2P">Compras (P2P)</option><option value="DOMINIO">Eventos de domínio</option></select></label>
      <label>De<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label><label>Até<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label></div>
    {d && <>
      <div className="cards"><Kpi rotulo="Casos" valor={d.casos} /><Kpi rotulo="Casos abertos" valor={d.casos_abertos} /><Kpi rotulo="Variantes" valor={d.variantes.length} /><Kpi rotulo="Desvios do modelo" valor={d.desvios.length} alerta={d.desvios.length > 0} /></div>
      {d.cobertura.aviso_vies && <div className="aviso">{d.cobertura.aviso_vies}</div>}
      <h3>Variantes mais comuns</h3><table><tbody>{d.variantes.map((v: any, i: number) => <tr key={i}><td>{v.caminho}</td><td className="num">{v.casos}</td></tr>)}</tbody></table>
      <h3>Tempo entre etapas</h3><table><thead><tr><th>Transição</th><th className="num">Casos</th><th className="num">Média (h)</th><th className="num">Média úteis (h)</th></tr></thead>
        <tbody>{d.etapas.map((e: any) => <tr key={e.transicao}><td>{e.transicao}</td><td className="num">{e.casos}</td><td className="num">{e.media_horas}</td><td className="num">{e.media_horas_uteis}</td></tr>)}</tbody></table>
      {d.modelo_aprovado && <p className="muted">Modelo aprovado: {d.modelo_aprovado.join(' → ')}</p>}
      {d.desvios.length > 0 && <><h3>Desvios</h3><ul>{d.desvios.slice(0, 50).map((x: any) => <li key={x.case_id}>{x.case_id}: {x.fora_de_ordem ? 'fora de ordem' : ''}{x.etapas_puladas.length ? ` pulou ${x.etapas_puladas.join(', ')}` : ''}</li>)}</ul></>}
      <p className="muted">Atualizado em {dt(d.atualizado_em)}.</p>
    </>}
  </>
}

function Configurador() {
  const { pode } = useAuth()
  const { exec, Avisos } = useMsg()
  const [regras, setRegras] = useState<any[]>([])
  const [configs, setConfigs] = useState<any[]>([])
  const [regra, setRegra] = useState<any | null>(null)
  const [esc, setEsc] = useState<any | null>(null)
  const [res, setRes] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>(`${I}/configurador/regras`).then(setRegras).catch(() => setRegras([]))
    api<any[]>(`${I}/configurador/configuracoes`).then(setConfigs).catch(() => setConfigs([]))
  }, [])
  useEffect(carregar, [carregar])
  const publicadas = regras.filter(r => r.estado === 'PUBLICADA')
  const r = publicadas.find(x => x.id === esc?.regra_id)
  return <>
    <Avisos />
    <div className="topo"><h2>Regras por família</h2>{pode('INT_CONFIGURADOR', 'regras') && <button onClick={() => setRegra({ familia: 'PERSIANA', modelos: '[]', dimensoes: '{"largura":{"min":400,"max":3000},"altura":{"min":400,"max":3200},"unidade":"mm","tolerancia_mm":5}', acabamentos: '{}', acessorios: '[]', acionamentos: 'MANUAL', preco_m2: 0, custo_m2: 0, desperdicio_percentual: 5, embalagem_m2: '' })}>Nova regra/versão</button>}</div>
    <table><thead><tr><th>Família</th><th>Versão</th><th>Modelos</th><th>Preço m²</th><th>Situação</th><th></th></tr></thead>
      <tbody>{regras.map(x => <tr key={x.id}><td>{rotuloCodigo(x.familia)}</td><td>{x.versao}</td><td>{x.modelos.length}</td><td>{brl(x.preco_m2)}</td><td><Situacao s={x.estado} /></td>
        <td>{x.estado === 'RASCUNHO' && pode('INT_CONFIGURADOR', 'regras') && <button className="pequeno primario" onClick={() => exec(() => api(`${I}/configurador/regras/${x.id}/publicar`, { method: 'POST' }), 'Regra publicada.', carregar)}>Publicar</button>}</td></tr>)}</tbody></table>
    <div className="topo"><h2>Configurações</h2>{publicadas.length > 0 && <button className="primario" onClick={() => { setRes(null); setEsc({ regra_id: publicadas[0].id, produto_base_id: publicadas[0].modelos[0]?.produto_id ?? '', colecao: '', acabamento: '', acionamento: 'MANUAL', largura: '', altura: '', fonte: 'medicao_tecnica', acessorios: [], quantidade: 1 }) }}>Configurar</button>}</div>
    <table><thead><tr><th>#</th><th>Escolhas</th><th>Qtd. técnica</th><th>Preço</th>{pode('INT_CONFIGURADOR', 'custo') && <th>Custo</th>}<th>Snapshot</th><th></th></tr></thead>
      <tbody>{configs.map(c => <tr key={c.id}><td>{c.id}</td><td>{[c.escolhas.colecao, c.escolhas.acabamento, c.escolhas.acionamento].filter(Boolean).join(' · ')}<div className="muted">{c.memoria_calculo}</div></td>
        <td>{c.quantidade_tecnica}</td><td>{brl(c.preco)}</td>{pode('INT_CONFIGURADOR', 'custo') && <td>{brl(c.custo)}</td>}<td>{c.hash_snapshot ? <code>{c.hash_snapshot.slice(0, 12)}…</code> : '—'}</td>
        <td>{c.estado === 'RASCUNHO' && <button className="pequeno" onClick={() => exec(() => api(`${I}/configurador/configuracoes/${c.id}/fechar`, { method: 'POST' }), 'Configuração fechada (snapshot assinado).', carregar)}>Fechar</button>}</td></tr>)}</tbody></table>
    {regra && <Modal titulo="Regra do configurador" onFechar={() => setRegra(null)} largo>
      <p className="muted">Modelos: [{'{'}"produto_id": 1, "colecoes": ["ROLO"]{'}'}]; acabamentos: {'{'}"ROLO": ["BLACKOUT"]{'}'}; acessórios: [{'{'}"codigo": "MOTOR", "preco": 900, "custo": 500, "exige": ["CONTROLE"]{'}'}]</p>
      <div className="form">
        <label>Família<select value={regra.familia} onChange={e => setRegra({ ...regra, familia: e.target.value })}>{['MODULO', 'REVESTIMENTO', 'PERSIANA', 'MOBILIARIO'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
        <label>Preço m²<input type="number" value={regra.preco_m2} onChange={e => setRegra({ ...regra, preco_m2: e.target.value })} /></label>
        <label>Custo m²<input type="number" value={regra.custo_m2} onChange={e => setRegra({ ...regra, custo_m2: e.target.value })} /></label>
        <label>Perda %<input type="number" value={regra.desperdicio_percentual} onChange={e => setRegra({ ...regra, desperdicio_percentual: e.target.value })} /></label>
        <label>Embalagem (m²)<input type="number" value={regra.embalagem_m2} onChange={e => setRegra({ ...regra, embalagem_m2: e.target.value })} /></label>
        <label className="span3">Acionamentos (vírgula)<input value={regra.acionamentos} onChange={e => setRegra({ ...regra, acionamentos: e.target.value })} /></label>
        {(['modelos', 'dimensoes', 'acabamentos', 'acessorios'] as const).map(k => <label key={k} className="span4">{rotuloCodigo(k)} (JSON)<textarea rows={2} value={regra[k]} onChange={e => setRegra({ ...regra, [k]: e.target.value })} /></label>)}
      </div>
      <div className="botoes"><button className="primario" onClick={async () => {
        let corpo: any
        try { corpo = { familia: regra.familia, modelos: JSON.parse(regra.modelos), dimensoes: JSON.parse(regra.dimensoes), acabamentos: JSON.parse(regra.acabamentos), acessorios: JSON.parse(regra.acessorios),
          acionamentos: String(regra.acionamentos).split(',').map((x: string) => x.trim()).filter(Boolean), preco_m2: Number(regra.preco_m2), custo_m2: Number(regra.custo_m2),
          desperdicio_percentual: Number(regra.desperdicio_percentual), embalagem_m2: regra.embalagem_m2 ? Number(regra.embalagem_m2) : null } } catch { return }
        if (await exec(() => api(`${I}/configurador/regras`, { body: corpo }), 'Rascunho criado (outra pessoa publica).', carregar)) setRegra(null)
      }}>Salvar rascunho</button></div>
    </Modal>}
    {esc && <Modal titulo="Configurar produto" onFechar={() => setEsc(null)} largo>
      <div className="form">
        <label>Regra<select value={esc.regra_id} onChange={e => setEsc({ ...esc, regra_id: Number(e.target.value) })}>{publicadas.map(x => <option key={x.id} value={x.id}>{rotuloCodigo(x.familia)} v{x.versao}</option>)}</select></label>
        <label>Modelo base<select value={esc.produto_base_id} onChange={e => setEsc({ ...esc, produto_base_id: Number(e.target.value) })}>{r?.modelos.map((m: any) => <option key={m.produto_id} value={m.produto_id}>#{m.produto_id}</option>)}</select></label>
        <label>Coleção<input value={esc.colecao} onChange={e => setEsc({ ...esc, colecao: e.target.value })} /></label>
        <label>Acabamento<input value={esc.acabamento} onChange={e => setEsc({ ...esc, acabamento: e.target.value })} /></label>
        <label>Largura ({r?.dimensoes?.unidade ?? 'mm'})<input type="number" value={esc.largura} onChange={e => setEsc({ ...esc, largura: e.target.value })} /></label>
        <label>Altura ({r?.dimensoes?.unidade ?? 'mm'})<input type="number" value={esc.altura} onChange={e => setEsc({ ...esc, altura: e.target.value })} /></label>
        <label>Fonte da medição<select value={esc.fonte} onChange={e => setEsc({ ...esc, fonte: e.target.value })}><option value="medicao_tecnica">Medição técnica</option><option value="projeto">Projeto</option><option value="cliente">Informada pelo cliente</option></select></label>
        <label>Quantidade<input type="number" min={1} value={esc.quantidade} onChange={e => setEsc({ ...esc, quantidade: Number(e.target.value) })} /></label>
        <label>Acionamento<select value={esc.acionamento} onChange={e => setEsc({ ...esc, acionamento: e.target.value })}>{(r?.acionamentos?.length ? r.acionamentos : ['MANUAL']).map((a: string) => <option key={a}>{a}</option>)}</select></label>
        <div className="span3">{r?.acessorios.map((a: any) => <label key={a.codigo} className="check"><input type="checkbox" checked={esc.acessorios.includes(a.codigo)} onChange={e => setEsc({ ...esc, acessorios: e.target.checked ? [...esc.acessorios, a.codigo] : esc.acessorios.filter((x: string) => x !== a.codigo) })} />{a.codigo} ({brl(a.preco)})</label>)}</div>
      </div>
      {res && !res.valido && <div className="erro">{res.erros.map((e: any) => `${e.opcao}: ${e.erro} (${e.sugestao})`).join(' · ')}</div>}
      <div className="botoes"><button className="primario" onClick={async () => {
        const r2: any = await exec(() => api(`${I}/configurador/configuracoes`, { body: { regra_id: esc.regra_id, escolhas: { produto_base_id: esc.produto_base_id, colecao: esc.colecao || null, acabamento: esc.acabamento || null,
          acionamento: esc.acionamento, acessorios: esc.acessorios, quantidade: esc.quantidade, medidas: { largura: Number(esc.largura), altura: Number(esc.altura), fonte: esc.fonte } } } }), 'Validado.', carregar)
        if (r2 && r2 !== true) { if (r2.valido === false) setRes(r2); else setEsc(null) }
      }}>Validar e salvar</button></div>
    </Modal>}
  </>
}

function Passaportes() {
  const { exec, Avisos } = useMsg()
  const [lista, setLista] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [f, setF] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(`${I}/passaportes`).then(setLista).catch(() => setLista([])) }, [])
  useEffect(() => { carregar(); api<any>('/cadastros/produtos').then(r => setProdutos(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setProdutos([])) }, [carregar])
  return <>
    <Avisos />
    <div className="topo"><p className="muted">O QR leva só um token. A página pública mostra apenas os campos marcados como PÚBLICO; pedido, NF e fornecedor nunca são públicos.</p>
      <button className="primario" onClick={() => setF({ produto_id: '', gtin: '', lote: '', serie: '', colecao: '', acabamento: '', manual: '', garantia_fim: '', nf: '' })}>Novo passaporte</button></div>
    <table><thead><tr><th>Produto</th><th>GTIN</th><th>Lote/série</th><th>Variante</th><th>Garantia</th><th>Link público</th></tr></thead>
      <tbody>{lista.map(p => <tr key={p.id}><td>{p.produto?.codigo} · {p.produto?.descricao}</td><td>{p.gtin ?? '—'}</td><td>{[p.rastreio?.lote, p.rastreio?.serie].filter(Boolean).join(' / ') || '—'}</td>
        <td>{[p.variante?.colecao, p.variante?.acabamento].filter(Boolean).join(' · ')}</td><td>{p.garantia?.fim ? dataBR(p.garantia.fim) : '—'}</td>
        <td><a href={p.link_digital} target="_blank" rel="noreferrer">{p.link_digital.slice(0, 22)}…</a></td></tr>)}</tbody></table>
    {f && <Modal titulo="Novo passaporte" onFechar={() => setF(null)}>
      <div className="form">
        <label className="span2">Produto<select value={f.produto_id} onChange={e => setF({ ...f, produto_id: Number(e.target.value) })}><option value="">—</option>{produtos.map(p => <option key={p.id} value={p.id}>{p.codigo} · {p.descricao}</option>)}</select></label>
        <label>GTIN (opcional)<input value={f.gtin} onChange={e => setF({ ...f, gtin: e.target.value })} /></label>
        <label>Lote<input value={f.lote} onChange={e => setF({ ...f, lote: e.target.value })} /></label>
        <label>Série<input value={f.serie} onChange={e => setF({ ...f, serie: e.target.value })} /></label>
        <label>Coleção<input value={f.colecao} onChange={e => setF({ ...f, colecao: e.target.value })} /></label>
        <label>Acabamento<input value={f.acabamento} onChange={e => setF({ ...f, acabamento: e.target.value })} /></label>
        <label>Manual (link)<input value={f.manual} onChange={e => setF({ ...f, manual: e.target.value })} /></label>
        <label>Garantia até<input type="date" value={f.garantia_fim} onChange={e => setF({ ...f, garantia_fim: e.target.value })} /></label>
        <label>NF (interno)<input value={f.nf} onChange={e => setF({ ...f, nf: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${I}/passaportes`, { body: { produto_id: f.produto_id, gtin: f.gtin || null,
        rastreio: { lote: f.lote || undefined, serie: f.serie || undefined }, variante: { colecao: f.colecao, acabamento: f.acabamento },
        documentos: f.manual ? [{ tipo: 'MANUAL', titulo: 'Manual de uso', url: f.manual }] : [], garantia: f.garantia_fim ? { fim: f.garantia_fim } : {},
        referencias_comerciais: f.nf ? { nf: f.nf } : {} } }), 'Passaporte criado.', carregar)) setF(null) }}>Criar</button></div>
    </Modal>}
  </>
}

export function PassaportePublico() {
  const { token } = useParams()
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { fetch(`/api/publico/passaporte/${token}`).then(async r => { if (!r.ok) throw new Error('Passaporte não encontrado'); setD(await r.json()) }).catch(e => setErro(e.message)) }, [token])
  return <div style={{ maxWidth: 640, margin: '40px auto', padding: '0 16px' }}>
    <h1>Passaporte do produto</h1>
    {erro && <div className="erro">{erro}</div>}
    {d && <div className="card">
      <h2>{d.produto?.descricao}</h2><p className="muted">{d.produto?.codigo}{d.gtin ? ` · GTIN ${d.gtin}` : ''}</p>
      {d.variante && <p>{[d.variante.colecao, d.variante.acabamento].filter(Boolean).join(' · ')}</p>}
      {d.documentos?.length > 0 && <><h3>Documentos</h3><ul>{d.documentos.map((x: any, i: number) => <li key={i}>{x.url ? <a href={x.url}>{x.titulo}</a> : x.titulo}</li>)}</ul></>}
      {d.garantia?.fim && <p>Garantia até {dataBR(d.garantia.fim)}</p>}
    </div>}
  </div>
}
