// claude-2 — 11/12/2026: rastreio do pedido (equipe) e pós-venda. As etapas saem do que cada setor já registra
// (venda, pedido à fábrica, confirmação, nota da fábrica, embarque, contêiner, recebimento, agenda); aqui a equipe vê
// as fontes, comunica nova data, manda os avisos pelo WhatsApp, importa o status da fábrica e cuida das reclamações.
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, brl, dataBR, getColigada, getFilial, getToken, num } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'

const R = '/rastreio'
const dh = (s?: string | null) => (s ? `${dataBR(s)}${s.length > 10 ? ` ${s.slice(11, 16)}` : ''}` : '—')
const SETOR: Record<string, string> = { POS_VENDA: 'Pós-venda', LOGISTICA: 'Logística', MONTAGEM: 'Montagem' }
const ENVIO: Record<string, string> = { NAO_SE_APLICA: '—', PENDENTE: 'Na fila', ENVIADO: 'Enviado', FALHOU: 'Falhou', SEM_SMTP: 'Sem e-mail configurado', A_ENVIAR: 'A enviar' }

function useDados<T>(caminho: string | null, inicial: T): [T, () => void, string, (m: string) => void] {
  const [d, setD] = useState<T>(inicial)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { if (caminho) api<T>(caminho).then(setD).catch(e => setErro(e.message)) }, [caminho])
  useEffect(carregar, [carregar])
  return [d, carregar, erro, setErro]
}

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}

function Abas() {
  const itens: [string, string][] = [['/comercial/rastreio', 'Vendas em andamento'], ['/comercial/pos-venda', 'Pós-venda'],
    ['/comercial/rastreio/whatsapp', 'Avisos por WhatsApp'], ['/comercial/rastreio/pesquisas', 'Pesquisa de satisfação'],
    ['/comercial/rastreio/configuracao', 'Configuração']]
  const navigate = useNavigate()
  return <div className="abas">{itens.map(([r, n]) => <button key={r} className={location.pathname === r ? 'ativa' : ''} onClick={() => navigate(r)}>{n}</button>)}</div>
}

// ---- vendas ---------------------------------------------------------------------------------------------------------
export function VendasRastreio() {
  const [busca, setBusca] = useState('')
  const [atrasadas, setAtrasadas] = useState(false)
  const [lista, , erro] = useDados<any[]>(`${R}/vendas?so_atrasadas=${atrasadas}${busca ? `&busca=${encodeURIComponent(busca)}` : ''}`, [])
  return (
    <>
      <div className="topo"><h1>Rastreio dos pedidos</h1><span className="muted">O que o cliente vê no portal, com as fontes de cada etapa.</span></div>
      <Abas />
      <div className="filtros"><input placeholder="Cliente ou nº da venda" value={busca} onChange={e => setBusca(e.target.value)} />
        <label><input type="checkbox" checked={atrasadas} onChange={e => setAtrasadas(e.target.checked)} /> Só com chegada prevista depois da data prometida</label></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Venda</th><th>Cliente</th><th>Marca</th><th>Situação</th><th>Próxima etapa</th><th className="num">Progresso</th><th>Data prometida</th><th>Chegada prevista</th></tr></thead>
        <tbody>{lista.map(v => <tr key={v.id}><td><Link to={`/comercial/rastreio/${v.id}`}>{v.numero}</Link></td><td>{v.cliente}</td><td>{v.marca}</td>
          <td>{v.etapa_atual_nome}</td><td>{v.proxima_etapa_nome ?? '—'}</td><td className="num">{v.progresso}%</td><td>{v.data_prometida ? dataBR(v.data_prometida) : '—'}</td>
          <td>{v.previsao_chegada ? dataBR(v.previsao_chegada) : '—'}{v.atrasado && <span className="status ti-VENCIDO" style={{ marginLeft: 6 }}>depois do prometido</span>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma venda em andamento.</div>}</div>
    </>
  )
}

export function VendaRastreio() {
  const { id } = useParams()
  const [d, recarregar, erro, setErro] = useDados<any>(`${R}/vendas/${id}`, null)
  const [prazo, setPrazo] = useState<any | null>(null)
  const [status, setStatus] = useState<any | null>(null)
  if (!d) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const promob = (arquivo: File | undefined) => {
    if (!arquivo) return
    const fd = new FormData(); fd.append('arquivo', arquivo)
    tentar(() => api(`${R}/vendas/${id}/promob`, { form: fd }), setErro, recarregar)
  }
  return (
    <>
      <div className="topo"><div><h1>Venda {d.numero} — {d.projeto || d.marca}</h1><span className="muted">{d.marca} · {d.situacao} ({d.estado})</span></div>
        <Link to="/comercial/rastreio">Voltar</Link></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="card rst-destaque">
        <div><span className="muted">Situação</span><br /><strong>{d.etapa_atual_nome}</strong>{d.proxima_etapa_nome && <><br /><span className="muted">Próxima: {d.proxima_etapa_nome}</span></>}</div>
        <div><span className="muted">Data prometida ao cliente</span><br /><strong>{d.data_prometida ? dataBR(d.data_prometida) : 'a definir'}</strong><br /><span className="muted">{d.prazo_origem}</span></div>
        <div><span className="muted">Chegada prevista</span><br /><strong>{d.previsao_chegada ? dataBR(d.previsao_chegada) : '—'}</strong><br /><span className="muted">{d.previsao_origem}</span></div>
        {d.atrasado && <div className="alerta" style={{ margin: 0 }}>A chegada prevista passou da data prometida: comunique a nova data ao cliente.</div>}
      </div>
      <div className="botoes">
        <button className="primario" onClick={() => setPrazo({ data: '', motivo: '' })}>Comunicar nova data</button>
        <button onClick={() => setStatus({ pedido: '', situacao: 'Em produção', data: '', previsao: '' })}>Registrar status da fábrica</button>
        <label className="botao">Importar pacote do Promob (.pct)<input type="file" accept=".pct,.zip,.xml" hidden onChange={e => promob(e.target.files?.[0])} /></label>
        <button onClick={async () => { const n = await pedirTexto('Nº do envelope de assinatura (Documentos › Assinaturas) com o cliente como signatário externo:'); if (n && /^\d+$/.test(n.trim())) tentar(() => api(`${R}/vendas/${id}/contrato`, { body: { envelope_id: Number(n) } }), setErro, recarregar) }}>Ligar contrato para assinar no portal</button>
      </div>
      {d.contratos_portal?.length > 0 && <div className="card"><h3>Contrato no portal</h3>
        {d.contratos_portal.map((x: any) => <div key={x.envelope_id}><strong>{x.titulo}</strong> <span className="muted">· envelope {x.envelope_id} · {x.estado.replace(/_/g, ' ').toLowerCase()} · prazo {dataBR(x.prazo)}</span>
          <ul>{x.signatarios.map((s: any, k: number) => <li key={k}>{s.nome} ({s.email}) — {s.estado.toLowerCase()}{s.data ? ` em ${dh(s.data)}` : ''}{s.metodo ? ` · ${s.metodo === 'PORTAL' ? 'pelo portal' : s.metodo.toLowerCase()}` : ''}</li>)}</ul></div>)}</div>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 18 }}>
        <div className="card"><h3>Etapas (o que o cliente vê)</h3>
          <div className="rst-trilha">{d.etapas.map((e: any, i: number) => <div key={e.codigo} className={`rst-etapa ${{ CONCLUIDA: 'feita', PARCIAL: 'parcial', ATUAL: 'atual' }[e.situacao as string] ?? 'pendente'}`}>
            <div className="rst-ponto">{e.situacao === 'CONCLUIDA' ? '✓' : i + 1}</div>
            <div><div className="rst-nome">{e.nome}{e.itens_total ? <span className="muted"> · {e.itens_concluidos}/{e.itens_total} itens</span> : null}</div>
              <div className="rst-info">{e.situacao === 'CONCLUIDA' || e.situacao === 'PARCIAL' ? `${dh(e.data)} · ${e.detalhe ?? ''}` : e.explicacao}</div></div></div>)}</div></div>
        <div className="card"><h3>Itens e fontes</h3>
          {d.itens.map((i: any) => <div key={i.item} style={{ marginBottom: 12 }}>
            <strong>{i.item}. {i.descricao}</strong> <span className="muted">· {num(i.quantidade, 2)} {i.unidade} · {i.origem === 'FABRICA' ? 'fábrica' : 'estoque'} · {i.etapa_nome}{i.previsao_chegada ? ` · chega ${dataBR(i.previsao_chegada)}` : ''}</span>
            <ul style={{ margin: '4px 0 0' }}>{i.linha_do_tempo.map((t: any) => <li key={t.etapa} className="muted">{t.nome}: {dh(t.data)} — {t.detalhe}</li>)}</ul></div>)}
        </div>
      </div>
      <h3>Avisos ao cliente</h3>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Aviso</th><th>E-mail</th><th>WhatsApp</th><th>Resposta do cliente</th></tr></thead>
        <tbody>{d.avisos.map((a: any) => <tr key={a.id}><td>{dh(a.data)}</td><td style={{ maxWidth: 520, whiteSpace: 'normal' }}><strong>{a.titulo}</strong><br /><span className="muted">{a.mensagem}</span></td>
          <td>{ENVIO[a.email] ?? a.email}{a.email_destino ? <><br /><span className="muted">{a.email_destino}</span></> : null}</td>
          <td>{a.whatsapp === 'A_ENVIAR' && a.whatsapp_link ? <><a href={a.whatsapp_link} target="_blank" rel="noreferrer">Abrir conversa</a>{' '}
            <button className="pequeno" onClick={() => tentar(() => api(`${R}/whatsapp/${a.id}/enviado`, { method: 'POST' }), setErro, recarregar)}>Enviado</button></> : ENVIO[a.whatsapp] ?? a.whatsapp}</td>
          <td>{a.ciencia ? `${a.ciencia.toLowerCase()}${a.resposta ? `: ${a.resposta}` : ''}` : a.lido ? 'lido' : '—'}</td></tr>)}</tbody></table>
        {d.avisos.length === 0 && <div className="vazio">Nenhum aviso ainda.</div>}</div>
      {(d.status_externos.length > 0 || d.listagens_promob.length > 0) && <>
        <h3>Status recebidos de fora e pacotes do Promob</h3>
        <div className="tabela"><table><thead><tr><th>Pedido</th><th>Etapa</th><th>Texto original</th><th>Data</th><th>Previsão</th><th>Fonte</th></tr></thead>
          <tbody>{d.status_externos.map((s: any, k: number) => <tr key={k}><td>{s.pedido}</td><td>{s.etapa}</td><td>{s.situacao_original}</td><td>{dh(s.data)}</td><td>{s.previsao ? dataBR(s.previsao) : '—'}</td><td>{s.sistema || s.fonte}</td></tr>)}
            {d.listagens_promob.map((x: any) => <tr key={`p${x.id}`}><td>{x.numero_pedido}</td><td>Pacote do Promob</td><td>{x.nome_arquivo} · {x.ambiente}</td><td>{dh(x.importado_em)}</td><td /><td>Promob · pedido {brl(x.total_pedido)}</td></tr>)}</tbody></table></div></>}
      {d.preferencias.length > 0 && <><h3>Pedidos do cliente sobre a agenda</h3>
        <div className="tabela"><table><tbody>{d.preferencias.map((p: any, k: number) => <tr key={k}><td>{dh(p.criado_em)}</td><td>{p.acao === 'CONFIRMA' ? 'Confirmou' : 'Prefere'} {p.tipo.toLowerCase()}{p.data ? ` em ${dataBR(p.data)}` : ''}{p.periodo ? ` (${p.periodo.toLowerCase()})` : ''}</td><td>{p.quem_recebe ? `Recebe: ${p.quem_recebe}` : ''} {p.observacao}</td></tr>)}</tbody></table></div></>}

      {prazo && <Modal titulo="Comunicar nova data ao cliente" onFechar={() => setPrazo(null)} estreito>
        <p className="muted">O cliente recebe o aviso no portal (e por e-mail/WhatsApp) e responde se está ciente ou discorda.</p>
        <div className="form"><label className="span2">Nova data<input type="date" value={prazo.data} onChange={e => setPrazo({ ...prazo, data: e.target.value })} /></label>
          <label className="span4">Motivo (o cliente lê)<textarea value={prazo.motivo} onChange={e => setPrazo({ ...prazo, motivo: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${R}/vendas/${id}/comunicar-prazo`, { body: prazo }), setErro, () => { setPrazo(null); recarregar() })}>Comunicar</button></div>
      </Modal>}
      {status && <Modal titulo="Status do pedido na fábrica" onFechar={() => setStatus(null)} estreito>
        <div className="form"><label className="span2">Nº do pedido na fábrica<input value={status.pedido} onChange={e => setStatus({ ...status, pedido: e.target.value })} /></label>
          <label className="span2">Situação<select value={status.situacao} onChange={e => setStatus({ ...status, situacao: e.target.value })}>
            {['Pedido enviado', 'Em produção', 'Faturado', 'Embarcado', 'Chegou'].map(x => <option key={x}>{x}</option>)}</select></label>
          <label className="span2">Data<input type="date" value={status.data} onChange={e => setStatus({ ...status, data: e.target.value })} /></label>
          <label className="span2">Nova previsão de chegada<input type="date" value={status.previsao} onChange={e => setStatus({ ...status, previsao: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${R}/status`, { body: { ...status, data: status.data || null, previsao: status.previsao || null } }), setErro, () => { setStatus(null); recarregar() })}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ---- pós-venda ------------------------------------------------------------------------------------------------------
function Foto({ id }: { id: number }) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    const h: Record<string, string> = {}
    const t = getToken(); if (t) h.Authorization = `Bearer ${t}`
    const c = getColigada(); if (c) h['X-Coligada-Id'] = c
    const f = getFilial(); if (f) h['X-Filial-Id'] = f
    let u: string | null = null
    fetch(`/api${R}/fotos/${id}`, { headers: h }).then(r => (r.ok ? r.blob() : null)).then(b => { if (b) { u = URL.createObjectURL(b); setUrl(u) } })
    return () => { if (u) URL.revokeObjectURL(u) }
  }, [id])
  return url ? <a href={url} target="_blank" rel="noreferrer"><img src={url} alt="Foto enviada pelo cliente" /></a> : <span className="muted">carregando foto…</span>
}

export function PosVenda() {
  const [setor, setSetor] = useState('')
  const [abertos, setAbertos] = useState(true)
  const [d, recarregar, erro, setErro] = useDados<any>(`${R}/posvenda?abertos=${abertos}${setor ? `&setor=${setor}` : ''}`, null)
  const [aberto, setAberto] = useState<any | null>(null)
  const [fabrica, setFabrica] = useState<any | null>(null)
  const abrir = (id: number) => tentar(async () => setAberto(await api(`${R}/posvenda/${id}`)), setErro)
  return (
    <>
      <div className="topo"><h1>Pós-venda</h1><span className="muted">Reclamações dos clientes e ocorrências de entrega e montagem, por setor.</span></div>
      <Abas />
      {erro && <div className="erro">{erro}</div>}
      {d && <div className="cards">
        <div className="card kpi"><div className="rotulo">Reclamações abertas</div><div className="valor">{d.resumo.chamados}</div></div>
        <div className={`card kpi${d.resumo.atrasados ? ' alerta' : ''}`}><div className="rotulo">Fora do prazo</div><div className="valor">{d.resumo.atrasados}</div></div>
        <div className="card kpi"><div className="rotulo">Ocorrências e preferências</div><div className="valor">{d.resumo.pendencias}</div></div>
        {Object.entries(d.resumo.por_setor).map(([s, n]) => <div key={s} className="card kpi"><div className="rotulo">{SETOR[s]}</div><div className="valor">{String(n)}</div></div>)}
      </div>}
      <div className="filtros"><select value={setor} onChange={e => setSetor(e.target.value)}><option value="">Todos os setores</option>{Object.entries(SETOR).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        <label><input type="checkbox" checked={abertos} onChange={e => setAbertos(e.target.checked)} /> Só abertos</label></div>
      {d && <>
        <h3>Reclamações (chamados)</h3>
        <div className="tabela"><table><thead><tr><th>Chamado</th><th>Cliente</th><th>Venda</th><th>Assunto</th><th>Setor</th><th>Situação</th><th>Prazo</th><th>Garantia</th></tr></thead>
          <tbody>{d.chamados.map((c: any) => <tr key={c.id} onClick={() => abrir(c.id)} style={{ cursor: 'pointer' }}><td>{c.chamado}</td><td>{c.cliente}</td><td>{c.venda}</td><td>{c.assunto}{c.reincidente ? ' · reincidente' : ''}</td>
            <td>{c.setor_nome}</td><td>{c.estado.replace(/_/g, ' ').toLowerCase()}</td><td>{dh(c.prazo_resolucao)}{c.atrasado && <span className="status ti-VENCIDO" style={{ marginLeft: 6 }}>atrasado</span>}</td>
            <td>{c.garantia?.elegivel ? `sim (${c.garantia.origem === 'GARANTIA_LEGAL' ? 'legal' : 'serviço'})` : 'não'}</td></tr>)}</tbody></table>
          {d.chamados.length === 0 && <div className="vazio">Nenhuma reclamação.</div>}</div>
        <h3>Ocorrências da entrega, assistências e preferências de agenda</h3>
        <div className="tabela"><table><thead><tr><th>Venda</th><th>Tipo</th><th>Descrição</th><th>Setor</th><th>Criticidade</th><th>Aberta em</th></tr></thead>
          <tbody>{d.pendencias.map((p: any) => <tr key={p.id}><td><Link to={`/comercial/rastreio/${p.formalizacao_id}`}>{p.venda}</Link></td><td>{p.tipo.replace(/_/g, ' ').toLowerCase()}</td><td>{p.descricao}</td><td>{p.setor_nome}</td><td>{p.criticidade}</td><td>{dh(p.aberta_em)}</td></tr>)}</tbody></table>
          {d.pendencias.length === 0 && <div className="vazio">Nada pendente.</div>}</div>
      </>}
      {aberto && <Modal titulo={`Chamado ${aberto.chamado} — ${aberto.assunto}`} onFechar={() => setAberto(null)}>
        <p>{aberto.descricao}</p>
        <p className="muted">Venda <Link to={`/comercial/rastreio/${aberto.formalizacao_id}`}>{aberto.venda}</Link>{aberto.item_descricao ? ` · item ${aberto.item_descricao}` : ''} · {aberto.setor_nome}
          · garantia {aberto.garantia?.elegivel ? `elegível até ${dataBR(aberto.garantia.data_fim)}` : 'não elegível'} · <Link to="/servicos/chamados">abrir em Serviços</Link></p>
        {aberto.fotos.length > 0 && <div className="rst-fotos">{aberto.fotos.map((f: number) => <Foto key={f} id={f} />)}</div>}
        <div className="botoes">{Object.entries(SETOR).filter(([s]) => s !== aberto.setor).map(([s, n]) =>
          <button key={s} onClick={() => tentar(async () => { setAberto(await api(`${R}/posvenda/${aberto.id}/encaminhar`, { body: { setor: s } })); recarregar() }, setErro)}>Encaminhar para {n}</button>)}
          <button className="primario" onClick={() => setFabrica({ descricao: aberto.descricao, enviar_email: false, prazo: '' })}>Reclamar com a fábrica</button></div>
        {aberto.reclamacoes_fabrica.length > 0 && <><h4>Com a fábrica</h4><ul>{aberto.reclamacoes_fabrica.map((r: any) => <li key={r.id}>
          {dh(r.criado_em)} · pedido {r.pedido_fabrica || '—'} · {r.situacao.toLowerCase()}{r.protocolo_fabrica ? ` · protocolo ${r.protocolo_fabrica}` : ''}{r.resposta ? ` — ${r.resposta}` : ''}
          {' '}<button className="pequeno" onClick={() => tentar(async () => {
            const resposta = await pedirTexto('Resposta da fábrica:'); if (!resposta) return
            await api(`${R}/posvenda/fabrica/${r.id}`, { method: 'PUT', body: { situacao: 'RESPONDIDA', resposta } }); setAberto(await api(`${R}/posvenda/${aberto.id}`))
          }, setErro)}>Registrar resposta</button></li>)}</ul></>}
      </Modal>}
      {fabrica && aberto && <Modal titulo="Reclamação à fábrica" onFechar={() => setFabrica(null)} estreito>
        <p className="muted">A fábrica e o nº do pedido saem da venda. Com e-mail configurado, a reclamação vai para o e-mail da fábrica.</p>
        <div className="form"><label className="span4">Descrição para a fábrica<textarea rows={4} value={fabrica.descricao} onChange={e => setFabrica({ ...fabrica, descricao: e.target.value })} /></label>
          <label className="span2">Prazo esperado<input type="date" value={fabrica.prazo} onChange={e => setFabrica({ ...fabrica, prazo: e.target.value })} /></label>
          <label className="span2"><input type="checkbox" checked={fabrica.enviar_email} onChange={e => setFabrica({ ...fabrica, enviar_email: e.target.checked })} /> Enviar por e-mail</label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
          await api(`${R}/posvenda/${aberto.id}/fabrica`, { body: { ...fabrica, prazo: fabrica.prazo || null } }); setFabrica(null); setAberto(await api(`${R}/posvenda/${aberto.id}`))
        }, setErro)}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ---- WhatsApp, pesquisa e configuração ------------------------------------------------------------------------------
export function WhatsAppRastreio() {
  const [lista, recarregar, erro, setErro] = useDados<any[]>(`${R}/whatsapp`, [])
  return (
    <>
      <div className="topo"><h1>Avisos por WhatsApp</h1><span className="muted">Sem custo: o link abre a conversa com o cliente e o texto pronto; depois de enviar, marque como enviado.</span></div>
      <Abas />
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Data</th><th>Cliente</th><th>Aviso</th><th></th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id}><td>{dh(a.data)}</td><td>{a.cliente}<br /><span className="muted">{a.numero}</span></td><td><strong>{a.titulo}</strong><br /><span className="muted">{a.mensagem}</span></td>
          <td className="botoes" style={{ marginTop: 0 }}><a href={a.link} target="_blank" rel="noreferrer">Abrir conversa</a>
            <button className="pequeno" onClick={() => tentar(() => api(`${R}/whatsapp/${a.id}/enviado`, { method: 'POST' }), setErro, recarregar)}>Enviado</button></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum aviso esperando envio.</div>}</div>
    </>
  )
}

export function PesquisasRastreio() {
  const [d, , erro] = useDados<any>(`${R}/pesquisas`, null)
  return (
    <>
      <div className="topo"><h1>Pesquisa de satisfação</h1><span className="muted">Enviada depois da entrega (ou da montagem). Nota de 0 a 6 vira chamado do pós-venda.</span></div>
      <Abas />
      {erro && <div className="erro">{erro}</div>}
      {d && <><div className="cards"><div className="card kpi"><div className="rotulo">NPS</div><div className="valor">{d.nps ?? '—'}</div></div>
        <div className="card kpi"><div className="rotulo">Respondidas</div><div className="valor">{d.respondidas} de {d.enviadas}</div></div></div>
        <div className="tabela"><table><thead><tr><th>Cliente</th><th>Momento</th><th className="num">Nota</th><th>Comentário</th><th>Respondida em</th></tr></thead>
          <tbody>{d.itens.map((p: any) => <tr key={p.id}><td><Link to={`/comercial/rastreio/${p.formalizacao_id}`}>{p.cliente}</Link></td><td>{p.momento.toLowerCase()}</td>
            <td className="num">{p.nota ?? '—'}</td><td>{p.comentario}{p.chamado_id ? ' · virou chamado' : ''}</td><td>{dh(p.respondida_em)}</td></tr>)}</tbody></table></div></>}
    </>
  )
}

export function ConfiguracaoRastreio() {
  const [c, recarregar, erro, setErro] = useDados<any>(`${R}/config`, null)
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [token, setToken] = useState<string | null>(null)
  const [import_, setImport] = useState<any | null>(null)
  useEffect(() => { api<any[]>('/usuarios').then(l => setUsuarios(l.filter(u => u.ativo !== false))).catch(() => setUsuarios([])) }, [])
  if (!c) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const salvar = (mudanca: any) => tentar(() => api(`${R}/config`, { method: 'PUT', body: { loja_ativa: c.loja_ativa, aviso_email: c.aviso_email, aviso_whatsapp: c.aviso_whatsapp,
    pesquisa_ativa: c.pesquisa_ativa, telefone_whatsapp_loja: c.telefone_whatsapp_loja, ...mudanca } }), setErro, recarregar)
  const planilha = (arquivo: File | undefined) => {
    if (!arquivo) return
    const fd = new FormData(); fd.append('arquivo', arquivo)
    tentar(async () => setImport(await api(`${R}/status/planilha`, { form: fd })), setErro)
  }
  return (
    <>
      <div className="topo"><h1>Configuração do rastreio</h1></div>
      <Abas />
      {erro && <div className="erro">{erro}</div>}
      <div className="card"><h3>Portal do cliente e avisos</h3>
        <label><input type="checkbox" checked={c.loja_ativa} onChange={e => salvar({ loja_ativa: e.target.checked })} /> Loja virtual (catálogo, carrinho e pagamento) ligada no portal</label><br />
        <label><input type="checkbox" checked={c.aviso_email} onChange={e => salvar({ aviso_email: e.target.checked })} /> Avisar o cliente por e-mail {c.smtp_configurado ? '' : <span className="muted">(falta configurar o servidor de e-mail: SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM)</span>}</label><br />
        <label><input type="checkbox" checked={c.aviso_whatsapp} onChange={e => salvar({ aviso_whatsapp: e.target.checked })} /> Preparar o aviso por WhatsApp para a equipe enviar</label><br />
        <label><input type="checkbox" checked={c.pesquisa_ativa} onChange={e => salvar({ pesquisa_ativa: e.target.checked })} /> Pesquisa de satisfação depois da entrega/montagem</label>
        <div className="form" style={{ marginTop: 10 }}><label className="span2">WhatsApp da loja (aparece para o cliente)<input defaultValue={c.telefone_whatsapp_loja ?? ''} onBlur={e => salvar({ telefone_whatsapp_loja: e.target.value || null })} placeholder="(92) 99999-0000" /></label></div>
      </div>
      <div className="card"><h3>Prazo de entrega por marca</h3><p className="muted">Vale quando a venda não tem data combinada. Sem prazo configurado, usa o padrão da marca (regras do Collab).</p>
        <div className="tabela"><table><thead><tr><th>Marca</th><th className="num">Dias</th><th>Tipo</th><th>Conta a partir de</th><th /></tr></thead>
          <tbody>{c.prazos.map((p: any) => <PrazoLinha key={p.marca_id} p={p} salvar={b => tentar(() => api(`${R}/config/prazos`, { method: 'PUT', body: b }), setErro, recarregar)} />)}</tbody></table></div></div>
      <div className="card"><h3>Quem recebe as reclamações</h3>
        <div className="form">{c.filas.map((f: any) => <label key={f.setor} className="span2">{f.nome}<select value={f.responsavel_id ?? ''} onChange={e => tentar(() => api(`${R}/config/filas`, { method: 'PUT', body: { setor: f.setor, responsavel_id: e.target.value ? Number(e.target.value) : null } }), setErro, recarregar)}>
          <option value="">Ninguém (fila geral de chamados)</option>{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>)}</div></div>
      <div className="card"><h3>Status do pedido vindo da fábrica</h3>
        <p className="muted">As marcas não têm API pública. O integrador (Focco Lojas, Linx Microvix ou a própria fábrica) manda o status com o token; sem integrador, importe a planilha (colunas pedido, situação, data e previsão). A nota fiscal da fábrica entra sozinha pela distribuição DF-e.</p>
        <div className="botoes"><button onClick={() => tentar(async () => setToken((await api<any>(`${R}/config/token`, { method: 'POST' })).token), setErro, recarregar)}>{c.token_criado_em ? 'Gerar novo token (o atual deixa de valer)' : 'Gerar token da integração'}</button>
          <label className="botao">Importar planilha de status<input type="file" accept=".xlsx,.xls,.csv" hidden onChange={e => planilha(e.target.files?.[0])} /></label></div>
        {c.token_criado_em && !token && <p className="muted">Token ativo desde {dh(c.token_criado_em)}.</p>}
        {token && <div className="alerta">Guarde este token agora (ele não aparece de novo): <code style={{ wordBreak: 'break-all' }}>{token}</code><br />
          Uso: POST /api/rastreio/integracao/status com o cabeçalho X-Token-Rastreio e uma lista de {'{'}"pedido", "situacao", "data", "previsao", "sistema"{'}'}.</div>}
        {import_ && <div className="alerta">{import_.importados} status importado(s), {import_.repetidos} repetido(s){import_.sem_venda.length ? `; pedidos sem venda ligada: ${import_.sem_venda.join(', ')}` : ''}
          {import_.ignorados.length > 0 && <ul>{import_.ignorados.map((i: any) => <li key={i.linha}>Linha {i.linha}: {i.motivo}</li>)}</ul>}</div>}
      </div>
    </>
  )
}

function PrazoLinha({ p, salvar }: { p: any; salvar: (b: any) => void }) {
  const [v, setV] = useState({ dias: p.dias ?? p.padrao_dias ?? '', tipo_dias: p.tipo_dias ?? 'CORRIDOS', base: p.base ?? 'ASSINATURA' })
  return <tr><td>{p.marca}{!p.dias && p.padrao_dias ? <span className="muted"> · padrão {p.padrao_dias} dias</span> : null}</td>
    <td className="num"><input type="number" min={1} style={{ width: 80 }} value={v.dias} onChange={e => setV({ ...v, dias: e.target.value })} /></td>
    <td><select value={v.tipo_dias} onChange={e => setV({ ...v, tipo_dias: e.target.value })}><option value="CORRIDOS">corridos</option><option value="UTEIS">úteis</option></select></td>
    <td><select value={v.base} onChange={e => setV({ ...v, base: e.target.value })}><option value="ASSINATURA">assinatura</option><option value="LIBERACAO">liberação para a fábrica</option></select></td>
    <td><button className="pequeno" disabled={!v.dias} onClick={() => salvar({ marca_id: p.marca_id, dias: Number(v.dias), tipo_dias: v.tipo_dias, base: v.base })}>Salvar</button></td></tr>
}
