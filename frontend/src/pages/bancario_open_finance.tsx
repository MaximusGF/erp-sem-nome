// Conexão bancária por Open Finance via agregador (Pluggy) — claude-1 — fechamento
// O widget oficial (Pluggy Connect) é carregado em tempo de execução, só nesta tela; não há dependência npm.
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR } from '../api'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const B = '/bancario/open-finance'
const carregados: Record<string, Promise<void>> = {}

function carregarScript(url: string): Promise<void> {
  if (!carregados[url]) {
    carregados[url] = new Promise((ok, falha) => {
      const s = document.createElement('script')
      s.src = url
      s.async = true
      s.onload = () => ok()
      s.onerror = () => { delete carregados[url]; falha(new Error('Não foi possível carregar o Pluggy Connect')) }
      document.body.appendChild(s)
    })
  }
  return carregados[url]
}

const Situacao = ({ s }: { s: string }) => <span className={`status ${s === 'CONECTADA' || s === 'CONFIRMADO' ? 'FATURADO' : ['CONSENTIMENTO_EXPIRADO', 'REVOGADA', 'LOGIN_ERRO', 'DESCONECTADA', 'RECUSADO', 'ERRO'].includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>

export function OpenFinance() {
  const [cfg, setCfg] = useState<any | null>(null)
  const [conexoes, setConexoes] = useState<any[]>([])
  const [contasErp, setContasErp] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const tentar = async (f: () => Promise<unknown>) => { try { setErro(''); await f() } catch (e: any) { setErro(e.message) } }
  const carregar = useCallback(() => {
    api<any>(`${B}/config`).then(setCfg).catch(() => undefined)
    api<any[]>(`${B}/conexoes`).then(setConexoes).catch(() => undefined)
  }, [])
  const registrar = useCallback((itemId: string) => tentar(async () => {
    const c: any = await api(`${B}/conexoes`, { body: { item_id: itemId } })
    setMsg(`${c.banco} conectado: vincule as contas abaixo.`); carregar()
  }), [carregar])
  useEffect(() => {
    carregar()
    api<any[]>('/financeiro/contas').then(setContasErp).catch(() => undefined)
    // retorno do Connect hospedado (redirect): ?itemId=...
    const item = new URLSearchParams(window.location.search).get('itemId')
    if (item) { registrar(item); window.history.replaceState(null, '', window.location.pathname) }
  }, [carregar, registrar])
  const abrirConnect = (tok: any) => tentar(async () => {
    if (tok.script_url) {
      await carregarScript(tok.script_url)
      const W: any = (window as any).PluggyConnect
      if (!W) throw new Error('Pluggy Connect não disponível no script configurado')
      new W({ connectToken: tok.connect_token, includeSandbox: tok.sandbox, updateItem: tok.item_id ?? undefined,
        onSuccess: (d: any) => registrar(d?.item?.id), onError: (e: any) => setErro(e?.message ?? 'Conexão não concluída') }).init()
    } else if (tok.connect_url) {
      const volta = encodeURIComponent(window.location.href.split('?')[0])
      window.location.href = `${tok.connect_url}?connect_token=${encodeURIComponent(tok.connect_token)}&redirect_url=${volta}`
    } else throw new Error('Configure a URL do script do Pluggy Connect ou do Connect hospedado')
  })
  const conectar = () => tentar(async () => abrirConnect(await api(`${B}/connect-token`, { body: {} })))
  const reconectar = (id: number) => tentar(async () => abrirConnect(await api(`${B}/conexoes/${id}/reconectar`, { body: {} })))
  const acao = (caminho: string, body: any = {}, texto?: (r: any) => string) => tentar(async () => {
    const r: any = await api(`${B}/${caminho}`, { body }); if (texto) setMsg(texto(r)); carregar()
  })
  const salvarCfg = () => tentar(async () => {
    setCfg(await api(`${B}/config`, { method: 'PUT', body: { ambiente: form.ambiente, base_url: form.base_url || null,
      connect_script_url: form.connect_script_url || null, connect_url: form.connect_url || null, client_id: form.client_id,
      client_secret: form.client_secret || null, segredo_webhook: form.segredo_webhook || null, ativo: form.ativo } }))
    setForm(null)
  })
  return (
    <>
      <div className="topo"><h2>Open Finance (agregador)</h2>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setForm({ ambiente: cfg?.ambiente ?? 'SANDBOX', base_url: cfg?.base_url ?? '', connect_script_url: cfg?.connect_script_url ?? '', connect_url: cfg?.connect_url ?? '', client_id: cfg?.client_id ?? '', client_secret: '', segredo_webhook: '', ativo: cfg?.ativo ?? true })}>Configurar Pluggy</button>
          <button className="primario" disabled={!cfg} onClick={conectar}>Conectar banco (Open Finance)</button></div></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      {!cfg && <p className="muted">Crie uma conta no Pluggy, cole o clientId e o clientSecret em "Configurar Pluggy" e clique em "Conectar banco".</p>}
      {conexoes.map(c => <div key={c.id} className="card">
        <p><strong>{c.banco}</strong> · <Situacao s={c.status} /> · consentimento até {dataBR(c.consentimento_ate)} · última sincronização {dataBR(c.ultima_sincronizacao)}{c.mensagem ? ` · ${c.mensagem}` : ''}</p>
        <div className="tabela"><table><thead><tr><th>Conta no banco</th><th>Número</th><th>Tipo</th><th className="num">Saldo</th><th>Conta do ERP</th><th>Extrato até</th></tr></thead>
          <tbody>{c.contas.map((x: any) => <tr key={x.id}><td>{x.nome}</td><td>{x.numero}</td><td>{x.tipo}</td><td className="num">{x.saldo != null ? brl(x.saldo) : '—'}</td>
            <td><select value={x.conta_bancaria_id ?? ''} disabled={!c.ativo} onChange={e => acao(`contas/${x.id}/vincular`, { conta_bancaria_id: e.target.value ? Number(e.target.value) : null })}>
              <option value="">— não vinculada —</option>{contasErp.map(k => <option key={k.id} value={k.id}>{k.descricao}</option>)}</select></td>
            <td>{dataBR(x.sincronizado_ate)}</td></tr>)}</tbody></table></div>
        <div className="botoes">{c.ativo && <>
          <button onClick={() => acao(`conexoes/${c.id}/sincronizar`, {}, r => `${r.importadas} transação(ões) importada(s) para a conciliação.`)}>Sincronizar extrato</button>
          <button onClick={() => acao(`conexoes/${c.id}/contas`)}>Atualizar contas</button>
          <button onClick={() => reconectar(c.id)}>Reconectar</button>
          <button className="perigo" onClick={async () => (await confirmar(`Desconectar ${c.banco}? O consentimento é revogado no agregador.`)) && acao(`conexoes/${c.id}/desconectar`)}>Desconectar</button></>}</div>
      </div>)}
      {form && <Modal titulo="Agregador Pluggy" onFechar={() => setForm(null)}>
        <div className="form">
          <label>Ambiente<select value={form.ambiente} onChange={e => setForm({ ...form, ambiente: e.target.value })}><option value="SANDBOX">Sandbox</option><option value="PRODUCAO">Produção</option></select></label>
          <label className="span3">URL da API<input value={form.base_url} placeholder="https://api.pluggy.ai" onChange={e => setForm({ ...form, base_url: e.target.value })} /></label>
          <label className="span2">clientId<input value={form.client_id} onChange={e => setForm({ ...form, client_id: e.target.value })} /></label>
          <label className="span2">clientSecret<input type="password" value={form.client_secret} placeholder={cfg?.segredos_cadastrados?.includes('client_secret') ? 'cadastrado (vazio mantém)' : ''} onChange={e => setForm({ ...form, client_secret: e.target.value })} /></label>
          <label className="span2">Segredo do webhook<input type="password" value={form.segredo_webhook} placeholder={cfg?.segredos_cadastrados?.includes('segredo_webhook') ? 'cadastrado (vazio mantém)' : ''} onChange={e => setForm({ ...form, segredo_webhook: e.target.value })} /></label>
          <label className="span2">Script do Pluggy Connect<input value={form.connect_script_url} placeholder="https://cdn.pluggy.ai/..." onChange={e => setForm({ ...form, connect_script_url: e.target.value })} /></label>
          <label className="span4">Connect hospedado (alternativa ao script)<input value={form.connect_url} onChange={e => setForm({ ...form, connect_url: e.target.value })} /></label>
          {cfg && <label className="span4">URL do webhook (cadastre no Pluggy com o cabeçalho X-Webhook-Secret)<input readOnly value={`${window.location.origin}/api${cfg.webhook}`} onFocus={e => e.target.select()} /></label>}
        </div>
        <div className="botoes"><button className="primario" onClick={salvarCfg}>Salvar</button></div>
      </Modal>}
    </>
  )
}
