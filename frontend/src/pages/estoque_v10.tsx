// claude-2 — V10 pacote A: agenda de doca, recebimento com bipagem, reposição automática, inventário cíclico e ondas
import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import LeitorCodigo from '../components/LeitorCodigo'
import { avisar } from '../components/Dialogo'
import { Abas, Sel, Situacao, tentar, useCad, useLista } from './estoque_wms'

const hora = (s?: string | null) => (s ? `${dataBR(s)} ${String(s).slice(11, 16)}` : '')

// ---- agenda de doca ------------------------------------------------------------------------------

export function AgendaDoca() {
  const { pode } = useAuth()
  const cad = useCad()
  const { lista, carregar, erro, setErro } = useLista('/estoque/agenda-doca')
  const [ocs, setOcs] = useState<any[]>([])
  const [form, setForm] = useState({ doca: '', dia: hoje(1), de: '08:00', ate: '09:00', ordem_id: '', fornecedor_id: '' })
  useEffect(() => { api('/compras/ordens?status=CONFIRMADA').then(setOcs).catch(() => undefined) }, [])
  const criar = () => tentar(() => api('/estoque/agenda-doca', { body: {
    doca: form.doca, inicio: `${form.dia}T${form.de}:00`, fim: `${form.dia}T${form.ate}:00`,
    ordem_id: form.ordem_id ? Number(form.ordem_id) : null, fornecedor_id: form.fornecedor_id ? Number(form.fornecedor_id) : null } }),
    setErro, () => { setForm({ ...form, doca: '' }); carregar() })
  const acao = (id: number, a: string) => tentar(() => api(`/estoque/agenda-doca/${id}/${a}`, { body: {} }), setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Agenda de doca</h1></div>
      <p className="muted">Cada janela reserva uma doca para um fornecedor ou OC. Duas janelas da mesma doca não podem se sobrepor.</p>
      {erro && <div className="erro">{erro}</div>}
      {pode('EST_ENTRADAS', 'incluir') && <div className="form">
        <label>Doca<input value={form.doca} onChange={e => setForm({ ...form, doca: e.target.value })} /></label>
        <label>Dia<input type="date" value={form.dia} onChange={e => setForm({ ...form, dia: e.target.value })} /></label>
        <label>Das<input type="time" value={form.de} onChange={e => setForm({ ...form, de: e.target.value })} /></label>
        <label>Às<input type="time" value={form.ate} onChange={e => setForm({ ...form, ate: e.target.value })} /></label>
        <label>OC<Sel itens={ocs} value={form.ordem_id} rotulo={o => `${o.numero} - ${o.fornecedor}`} onChange={v => setForm({ ...form, ordem_id: v })} /></label>
        <label>Fornecedor (sem OC)<Sel itens={cad.parceiros.filter(p => p.eh_fornecedor)} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
        <div className="botoes"><button className="primario" disabled={!form.doca} onClick={criar}>Agendar janela</button></div>
      </div>}
      <div className="tabela"><table><thead><tr><th>Doca</th><th>Janela</th><th>Fornecedor</th><th>OC</th><th>Situação</th><th>Chegada</th><th /></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id}><td>{a.doca}</td><td>{hora(a.inicio)} - {String(a.fim).slice(11, 16)}</td><td>{a.fornecedor}</td><td>{a.oc}</td>
          <td><Situacao s={a.status} /></td><td>{a.chegada_em ? `${hora(a.chegada_em)} · ${a.chegada}` : ''}</td>
          <td>{pode('EST_ENTRADAS', 'alterar') && a.status === 'AGENDADA' && <button className="pequeno" onClick={() => acao(a.id, 'chegada')}>Chegou</button>}
            {pode('EST_ENTRADAS', 'alterar') && a.status === 'CHEGOU' && <button className="pequeno" onClick={() => acao(a.id, 'concluir')}>Concluir</button>}
            {pode('EST_ENTRADAS', 'cancelar') && ['AGENDADA', 'CHEGOU'].includes(a.status) && <button className="pequeno perigo" onClick={() => acao(a.id, 'cancelar')}>Cancelar</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma janela agendada.</div>}</div>
    </>
  )
}

// ---- recebimento com bipagem ---------------------------------------------------------------------

function ConferenciaBipada() {
  const { pode } = useAuth()
  const { lista, carregar, erro, setErro } = useLista('/estoque/conferencias?status=EM_CONFERENCIA')
  const [sel, setSel] = useState<any>(null)
  const [bip, setBip] = useState<any[]>([])
  const [volume, setVolume] = useState('')
  const [lote, setLote] = useState('')
  const abrir = (id: number) => api(`/estoque/conferencias/${id}`).then(c => { setSel(c); api(`/estoque/conferencias/${id}/bipagens`).then(setBip) })
  const ler = async (codigo: string) => {
    try {
      setErro('')
      await api(`/estoque/conferencias/${sel.id}/bipar`, { body: { leitura: codigo, volume: volume || null, lote: lote || null } })
      setVolume('')
      setBip(await api(`/estoque/conferencias/${sel.id}/bipagens`))
    } catch (e: any) { setErro(e.message) }
  }
  const concluir = (item_id: number) => tentar(() => api(`/estoque/conferencias/${sel.id}/bipagem/concluir`, { body: { item_id, lote: lote || null } }), setErro, () => { abrir(sel.id); carregar() })
  return (
    <>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Documento</th><th className="num">Itens</th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id} className={`clicavel${sel?.id === c.id ? ' selecionada' : ''}`} onClick={() => abrir(c.id)}><td>{c.numero}</td><td>{c.documento_ref}</td><td className="num">{c.itens.length}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma conferência em andamento.</div>}</div>
      {sel && pode('EST_CONFERENCIAS', 'contar') && <>
        <h2>Conferência {sel.numero} · contagem cega</h2>
        <div className="filtros">
          <label>Etiqueta do volume (opcional)<input value={volume} onChange={e => setVolume(e.target.value)} /></label>
          <label>Lote (opcional)<input value={lote} onChange={e => setLote(e.target.value)} /></label>
        </div>
        <LeitorCodigo rotulo="Código do produto (GTIN)" aoLer={ler} />
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Bipado</th><th>Por lote</th><th>Situação</th><th /></tr></thead>
          <tbody>{sel.itens.map((i: any) => { const b = bip.find(x => x.item_id === i.id); return <tr key={i.id}><td>{i.produto}</td><td className="num">{num(b?.bipado ?? 0, 2)}</td>
            <td>{(b?.por_lote ?? []).map((l: any) => `${l.lote ?? 'sem lote'}: ${num(l.quantidade, 2)}`).join(' · ')}</td><td><Situacao s={i.status} /></td>
            <td>{b?.bipado > 0 && <button className="pequeno" onClick={() => concluir(i.id)}>Concluir contagem</button>}</td></tr> })}</tbody></table></div>
      </>}
    </>
  )
}

function EntradasPrevistas() {
  const { pode } = useAuth()
  const { lista, carregar, erro, setErro } = useLista('/estoque/entradas-previstas?status=PREVISTA')
  const [sel, setSel] = useState<number | null>(null)
  const atual = lista.find(e => e.id === sel)
  const ler = async (codigo: string) => {
    try { setErro(''); await api(`/estoque/entradas-previstas/${sel}/bipar`, { body: { leitura: codigo } }); carregar() } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <p className="muted">Entradas anunciadas pelo aviso de embarque do fornecedor. Bipe a etiqueta de cada volume na chegada; o que faltar vira divergência ao fechar.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>OC</th><th>Previsão</th><th className="num">Volumes lidos</th></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className={`clicavel${sel === e.id ? ' selecionada' : ''}`} onClick={() => setSel(e.id)}><td>{e.oc}</td><td>{dataBR(e.previsao)}</td><td className="num">{e.volumes_recebidos} / {e.volumes_esperados}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma entrada prevista.</div>}</div>
      {atual && <>
        {pode('EST_CONFERENCIAS', 'contar') && <LeitorCodigo rotulo="Etiqueta do volume" aoLer={ler} />}
        <ul>{atual.volumes.map((v: any) => <li key={v.identificador}>{v.recebido ? '✔' : '○'} {v.identificador}{v.conteudo ? ` — ${v.conteudo}` : ''}</li>)}</ul>
        {pode('EST_CONFERENCIAS', 'finalizar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/estoque/entradas-previstas/${atual.id}/fechar`, { body: {} }), setErro, async (r: any) => { await avisar(r.faltantes.length ? `Divergência: faltam ${r.faltantes.join(', ')}` : 'Todos os volumes conferidos'); setSel(null); carregar() })}>Fechar conferência de volumes</button></div>}
      </>}
    </>
  )
}

export function RecebimentoBipagem() {
  const [aba, setAba] = useState('conf')
  return (
    <>
      <div className="topo"><h1>Recebimento com leitura de código</h1></div>
      <p className="muted">Use o leitor USB (o código é digitado sozinho) ou a câmera do celular, quando o navegador permitir; também dá para digitar.</p>
      <Abas abas={[['conf', 'Conferência por produto'], ['prev', 'Volumes do aviso de embarque']]} ativa={aba} onTrocar={setAba} />
      {aba === 'conf' ? <ConferenciaBipada /> : <EntradasPrevistas />}
    </>
  )
}

// ---- reposição automática ------------------------------------------------------------------------

export function ReposicaoAutomatica() {
  const { pode } = useAuth()
  const [cfg, setCfg] = useState<any>({ ativo: false, teto_valor: 0 })
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  useEffect(() => { api('/estoque/reposicao/automatica').then(setCfg).catch(e => setErro(e.message)) }, [])
  return (
    <>
      <div className="topo"><h1>Reposição automática</h1></div>
      <p className="muted">Todo dia o sistema calcula as sugestões de reposição e abre as requisições de compra até o teto de valor definido aqui. Acima do teto, a sugestão espera a decisão de uma pessoa.</p>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}
      <div className="form">
        <label className="check"><input type="checkbox" checked={!!cfg.ativo} onChange={e => setCfg({ ...cfg, ativo: e.target.checked })} /> Reposição automática ligada</label>
        <label>Teto de valor por rodada (R$)<input type="number" step="any" value={cfg.teto_valor ?? 0} onChange={e => setCfg({ ...cfg, teto_valor: e.target.value })} /></label>
      </div>
      {pode('EST_REPOSICAO', 'calcular') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/estoque/reposicao/automatica', { method: 'PUT', body: { ativo: !!cfg.ativo, teto_valor: Number(cfg.teto_valor || 0) } }), setErro, r => { setCfg(r); setOk('Configuração salva') })}>Salvar</button></div>}
    </>
  )
}

// ---- inventário cíclico --------------------------------------------------------------------------

export function InventarioCiclico() {
  const { pode } = useAuth()
  const cad = useCad()
  const [plano, setPlano] = useState<any>({ ativo: false, local_id: '', itens: 20, dias_sem_recontar: 30 })
  const [sug, setSug] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  useEffect(() => { api('/estoque/inventarios/ciclico/plano').then(p => setPlano({ ...p, local_id: p.local_id ?? '' })).catch(e => setErro(e.message)) }, [])
  const corpo = () => ({ local_id: Number(plano.local_id), ativo: !!plano.ativo, itens: Number(plano.itens), dias_sem_recontar: Number(plano.dias_sem_recontar) })
  const ver = useCallback(() => { if (plano.local_id) api(`/estoque/inventarios/ciclico/sugestao?local_id=${plano.local_id}&itens=${plano.itens}&dias=${plano.dias_sem_recontar}`).then(setSug).catch(e => setErro(e.message)) }, [plano.local_id, plano.itens, plano.dias_sem_recontar])
  useEffect(ver, [ver])
  return (
    <>
      <div className="topo"><h1>Inventário cíclico</h1></div>
      <p className="muted">Toda semana o sistema abre um inventário com os itens de maior risco (valor, giro e divergências passadas) que não foram contados no período.</p>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}
      <div className="form">
        <label>Local<Sel itens={cad.locais} value={plano.local_id} rotulo={cad.rotLocal} onChange={v => setPlano({ ...plano, local_id: v })} /></label>
        <label>Itens por inventário<input type="number" min={1} max={60} value={plano.itens} onChange={e => setPlano({ ...plano, itens: e.target.value })} /></label>
        <label>Dias sem recontar<input type="number" min={0} value={plano.dias_sem_recontar} onChange={e => setPlano({ ...plano, dias_sem_recontar: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={!!plano.ativo} onChange={e => setPlano({ ...plano, ativo: e.target.checked })} /> Gerar toda semana</label>
      </div>
      {pode('EST_INVENTARIO', 'incluir') && <div className="botoes">
        <button disabled={!plano.local_id} onClick={() => tentar(() => api('/estoque/inventarios/ciclico/gerar', { body: corpo() }), setErro, (r: any) => setOk(`Inventário ${r.numero} aberto com ${r.itens} item(ns)`))}>Gerar agora</button>
        <button className="primario" disabled={!plano.local_id} onClick={() => tentar(() => api('/estoque/inventarios/ciclico/plano', { method: 'PUT', body: corpo() }), setErro, () => setOk('Plano salvo'))}>Salvar plano</button></div>}
      <h2>Itens sugeridos</h2>
      <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Risco</th></tr></thead>
        <tbody>{sug.map(s => <tr key={s.produto_id}><td>{s.produto}</td><td className="num">{num(s.score, 2)}</td></tr>)}</tbody></table>
        {sug.length === 0 && <div className="vazio">Nenhum item elegível.</div>}</div>
    </>
  )
}

// ---- ondas de separação --------------------------------------------------------------------------

export function Ondas() {
  const { pode } = useAuth()
  const cad = useCad()
  const { lista, carregar, erro, setErro } = useLista('/estoque/ondas')
  const [pedidos, setPedidos] = useState<any[]>([])
  const [marc, setMarc] = useState<number[]>([])
  const [form, setForm] = useState({ rota: '', data_entrega: hoje(1), prioridade: 3 })
  const [ops, setOps] = useState<string[]>([])
  const [aberta, setAberta] = useState<number | null>(null)
  const [fora, setFora] = useState<any[]>([])
  useEffect(() => { api('/movimentos?classe=VENDA&status=APROVADO').then(setPedidos).catch(() => undefined) }, [])
  const gerar = () => tentar(() => api('/estoque/ondas', { body: { ...form, prioridade: Number(form.prioridade), movimento_ids: marc } }), setErro, (r: any) => { setFora(r.pedidos_fora ?? []); setMarc([]); carregar() })
  const onda = lista.find(o => o.id === aberta)
  return (
    <>
      <div className="topo"><h1>Ondas de separação</h1></div>
      <p className="muted">Agrupa pedidos da mesma rota numa onda. Pedido sem saldo fica de fora e é listado com o motivo. Depois, distribua as tarefas entre os operadores.</p>
      {erro && <div className="erro">{erro}</div>}
      {pode('EST_SEPARACAO', 'incluir') && <>
        <div className="form">
          <label>Rota<input value={form.rota} onChange={e => setForm({ ...form, rota: e.target.value })} /></label>
          <label>Entrega<input type="date" value={form.data_entrega} onChange={e => setForm({ ...form, data_entrega: e.target.value })} /></label>
          <label>Prioridade (1-5)<input type="number" min={1} max={5} value={form.prioridade} onChange={e => setForm({ ...form, prioridade: Number(e.target.value) })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th /><th>Pedido</th><th>Cliente</th><th>Data</th></tr></thead>
          <tbody>{pedidos.map(p => <tr key={p.id}><td><input type="checkbox" checked={marc.includes(p.id)} onChange={e => setMarc(e.target.checked ? [...marc, p.id] : marc.filter(x => x !== p.id))} /></td><td>{p.numero ?? p.id}</td><td>{p.parceiro ?? p.parceiro_nome}</td><td>{dataBR(p.data)}</td></tr>)}</tbody></table>
          {pedidos.length === 0 && <div className="vazio">Nenhum pedido aprovado para separar.</div>}</div>
        <div className="botoes"><button className="primario" disabled={!marc.length || form.rota.length < 2} onClick={gerar}>Gerar onda</button></div>
      </>}
      {fora.length > 0 && <div className="aviso">Ficaram de fora: {fora.map(f => `pedido ${f.movimento_id} (${f.motivo})`).join('; ')}</div>}
      <h2>Ondas</h2>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Rota</th><th>Entrega</th><th className="num">Pedidos</th><th className="num">Tarefas</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className={`clicavel${aberta === o.id ? ' selecionada' : ''}`} onClick={() => setAberta(o.id)}><td>{o.numero}</td><td>{o.rota}</td><td>{dataBR(o.data_entrega)}</td><td className="num">{o.separacoes.length}</td><td className="num">{o.tarefas.length}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma onda.</div>}</div>
      {onda && <>
        <h2>Onda {onda.numero}</h2>
        {pode('EST_SEPARACAO', 'alterar') && <div className="filtros">
          <label>Operadores<select multiple value={ops} onChange={e => setOps(Array.from(e.target.selectedOptions).map(x => x.value))}>{cad.usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
          <button disabled={!ops.length} onClick={() => tentar(() => api(`/estoque/ondas/${onda.id}/distribuir`, { body: { operadores: ops.map(Number) } }), setErro, carregar)}>Distribuir tarefas</button></div>}
        <div className="tabela"><table><thead><tr><th>Ordem</th><th>Linha</th><th>Operador</th><th>Situação</th></tr></thead>
          <tbody>{onda.tarefas.map((t: any) => <tr key={t.id}><td>{t.ordem}</td><td>{t.linha_id}</td><td>{cad.nomeUsuario(t.operador_id)}</td><td><Situacao s={t.status} /></td></tr>)}</tbody></table></div>
      </>}
    </>
  )
}
