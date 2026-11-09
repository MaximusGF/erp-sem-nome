// Bancos conectados por Open Finance, como no app do banco: "Conectar banco" abre a lista oficial de instituições
// (Pluggy Connect, agregador autorizado no Open Finance Brasil), a pessoa autoriza no app/site do próprio banco e a
// conexão fica ativa até ela clicar em "Desconectar". O widget é carregado só quando a pessoa clica; não há
// dependência npm. A senha do banco nunca passa pelo ERP: o consentimento acontece no ambiente do banco.
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'
import Icone from '../components/Icone'

const B = '/bancario/open-finance'
const carregados: Record<string, Promise<void>> = {}

function carregarScript(url: string): Promise<void> {
  if (!carregados[url]) {
    carregados[url] = new Promise((ok, falha) => {
      const s = document.createElement('script')
      s.src = url
      s.async = true
      s.onload = () => ok()
      s.onerror = () => { delete carregados[url]; falha(new Error('Não foi possível abrir a lista de bancos. Verifique a internet e tente de novo.')) }
      document.body.appendChild(s)
    })
  }
  return carregados[url]
}

const ESTADO: Record<string, { texto: string; tom: 'ok' | 'alerta' | 'erro' | 'neutro' }> = {
  CONECTADA: { texto: 'Conectado', tom: 'ok' },
  ATUALIZANDO: { texto: 'Atualizando', tom: 'neutro' },
  AGUARDANDO_USUARIO: { texto: 'Aguardando você no banco', tom: 'alerta' },
  LOGIN_ERRO: { texto: 'Autorização recusada', tom: 'erro' },
  CONSENTIMENTO_EXPIRADO: { texto: 'Autorização vencida', tom: 'erro' },
  REVOGADA: { texto: 'Autorização revogada no banco', tom: 'erro' },
  DESCONECTADA: { texto: 'Desconectado', tom: 'neutro' },
  ERRO: { texto: 'Com erro', tom: 'erro' },
}
const TIPO_CONTA: Record<string, string> = { CHECKING_ACCOUNT: 'Conta corrente', SAVINGS_ACCOUNT: 'Poupança', CREDIT_CARD: 'Cartão de crédito', BANK: 'Conta', CREDIT: 'Crédito' }

function Logo({ c }: { c: any }) {
  const [falhou, setFalhou] = useState(false)
  if (c.logo_url && !falhou) return <img className="of-logo" src={c.logo_url} alt="" onError={() => setFalhou(true)} />
  return <span className="of-logo of-logo-letra" style={c.cor ? { background: c.cor } : undefined} aria-hidden="true">{(c.banco || '?').charAt(0)}</span>
}

export function OpenFinance() {
  const { pode, me } = useAuth()
  const [cfg, setCfg] = useState<any | null | undefined>(undefined)
  const [conexoes, setConexoes] = useState<any[]>([])
  const [contasErp, setContasErp] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const [abrindo, setAbrindo] = useState(false)
  const [historico, setHistorico] = useState(false)
  const tentar = async (f: () => Promise<unknown>) => { try { setErro(''); await f() } catch (e: any) { setErro(e.message) } }
  const carregar = useCallback(() => {
    api<any>(`${B}/config`).then(setCfg).catch(() => setCfg(null))
    api<any[]>(`${B}/conexoes`).then(setConexoes).catch(() => undefined)
  }, [])
  const registrar = useCallback((itemId: string) => tentar(async () => {
    const c: any = await api(`${B}/conexoes`, { body: { item_id: itemId } })
    setMsg(`${c.banco} conectado. Agora escolha em qual conta do ERP cada conta do banco entra.`); carregar()
  }), [carregar])
  const [finalizando, setFinalizando] = useState(false)
  useEffect(() => {
    carregar()
    api<any[]>('/financeiro/contas').then(setContasErp).catch(() => undefined)
    const qs = new URLSearchParams(window.location.search)
    const item = qs.get('itemId') || qs.get('item_id')
    let antes: number | null = null
    try { const v = sessionStorage.getItem('of-conectando'); antes = v === null ? null : Number(v) } catch { /* sem armazenamento */ }
    if (item) registrar(item)
    if (item || antes !== null || qs.toString()) window.history.replaceState(null, '', window.location.pathname)
    if (!item && antes === null) return
    // voltou do banco: o aviso do agregador registra a conexão; a tela espera até 90 s
    try { sessionStorage.removeItem('of-conectando') } catch { /* sem armazenamento */ }
    setFinalizando(true)
    const inicio = Date.now()
    const t = setInterval(async () => {
      const lista = await api<any[]>(`${B}/conexoes`).catch(() => null)
      if (lista) setConexoes(lista)
      const ativas = (lista ?? []).filter(c => c.ativo).length
      if ((antes !== null && ativas > antes) || item || Date.now() - inicio > 90000) {
        clearInterval(t); setFinalizando(false)
        if (antes !== null && ativas > antes) setMsg('Banco conectado. Escolha em qual conta do ERP cada conta do banco entra.')
        else if (!item) setMsg('Se você concluiu a autorização no banco, a conexão aparece aqui em instantes. Atualize a página.')
      }
    }, 3000)
    return () => clearInterval(t)
  }, [carregar, registrar])
  const abrirConnect = (tok: any) => tentar(async () => {
    if (tok.script_url) {
      await carregarScript(tok.script_url)
      const W: any = (window as any).PluggyConnect
      if (!W) throw new Error('A lista de bancos não abriu. Tente de novo em instantes.')
      new W({ connectToken: tok.connect_token, includeSandbox: tok.sandbox, updateItem: tok.item_id ?? undefined,
        onSuccess: (d: any) => { try { sessionStorage.removeItem('of-conectando') } catch { /* */ } registrar(d?.item?.id) }, onError: (e: any) => setErro(e?.message ?? 'A conexão não foi concluída no banco.') }).init()
    } else if (tok.connect_url) {
      const volta = encodeURIComponent(window.location.href.split('?')[0])
      window.location.href = `${tok.connect_url}?connect_token=${encodeURIComponent(tok.connect_token)}&redirect_url=${volta}`
    } else throw new Error('O Open Finance da empresa ainda não está ativado.')
  })
  const retorno = () => `${window.location.origin}/bancario/open-finance`
  const marcarSaida = () => { try { sessionStorage.setItem('of-conectando', String(conexoes.filter(c => c.ativo).length)) } catch { /* sem armazenamento */ } }
  const conectar = async () => {
    setAbrindo(true)
    await tentar(async () => { const tok = await api(`${B}/connect-token`, { body: { retorno_url: retorno() } }); marcarSaida(); await abrirConnect(tok) })
    setAbrindo(false)
  }
  const renovar = (id: number) => tentar(async () => { const tok = await api(`${B}/conexoes/${id}/reconectar`, { body: { retorno_url: retorno() } }); marcarSaida(); await abrirConnect(tok) })
  const acao = (caminho: string, body: any = {}, texto?: (r: any) => string) => tentar(async () => {
    const r: any = await api(`${B}/${caminho}`, { body }); if (texto) setMsg(texto(r)); carregar()
  })
  const salvarCfg = () => tentar(async () => {
    setCfg(await api(`${B}/config`, { method: 'PUT', body: { ambiente: form.ambiente, base_url: form.base_url || null,
      connect_script_url: form.connect_script_url || null, connect_url: form.connect_url || null, client_id: form.client_id,
      client_secret: form.client_secret || null, segredo_webhook: form.segredo_webhook || null, ativo: form.ativo } }))
    setForm(null); setMsg('Open Finance ativado. Já dá para conectar os bancos.')
  })
  const abrirCfg = () => setForm({ ambiente: cfg?.ambiente ?? 'SANDBOX', base_url: cfg?.base_url ?? '', connect_script_url: cfg?.connect_script_url ?? '',
    connect_url: cfg?.connect_url ?? '', client_id: cfg?.client_id ?? '', client_secret: '', segredo_webhook: '', ativo: cfg?.ativo ?? true })

  const ativas = conexoes.filter(c => c.ativo)
  const antigas = conexoes.filter(c => !c.ativo)
  const podeConectar = pode('BAN_OPEN_FINANCE', 'conectar')
  const podeAlterar = pode('BAN_OPEN_FINANCE', 'alterar')
  const ativo = cfg && cfg.ativo
  return (
    <>
      <div className="topo ficha-topo">
        <div className="ficha-titulo">
          <h1>Bancos conectados</h1>
          <p>Open Finance: o ERP lê saldos e extratos das contas que você autorizar no próprio banco.</p>
        </div>
        <div className="botoes">
          {me.usuario.admin && cfg?.origem !== 'AMBIENTE' && <button onClick={abrirCfg}>Configuração (TI)</button>}
          {podeConectar && <button className="primario" disabled={!ativo || abrindo || finalizando} onClick={conectar}>
            {abrindo ? 'Abrindo a lista de bancos…' : 'Conectar banco'}</button>}
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="ok">{msg}</div>}
      {cfg?.ambiente === 'SANDBOX' && ativo && <p className="ficha-regra"><Icone nome="info" tamanho={16} /><span><strong>Ambiente de teste</strong>
        a lista mostra bancos de teste. Para conectar contas reais, a TI muda o ambiente para Produção.</span></p>}

      <ol className="of-passos" aria-label="Como funciona">
        <li><strong>Escolha o banco</strong><span>“Conectar banco” abre a lista oficial de instituições do Open Finance.</span></li>
        <li><strong>Autorize no seu banco</strong><span>Você entra no app ou site do banco e confirma o compartilhamento. Sua senha não passa pelo ERP.</span></li>
        <li><strong>Pronto</strong><span>O banco fica conectado até você clicar em “Desconectar” ou a autorização vencer.</span></li>
      </ol>

      {finalizando && <section className="ficha-bloco of-vazio of-finalizando" aria-live="polite">
        <h2>Finalizando a conexão com o banco…</h2>
        <p>Você autorizou no banco e voltou para o ERP. Estamos recebendo a confirmação e as contas; isso leva alguns segundos.</p>
      </section>}

      {cfg === null && <section className="ficha-bloco of-vazio">
        <h2>O Open Finance ainda não foi liberado</h2>
        <p>A TI precisa ligar a conta da empresa no agregador uma única vez. Depois disso é só clicar em “Conectar banco”.</p>
        {me.usuario.admin && <p className="muted">Para a TI: defina PLUGGY_CLIENT_ID, PLUGGY_CLIENT_SECRET, PLUGGY_AMBIENTE (SANDBOX ou PRODUCAO) e
          URL_PUBLICA nas variáveis do servidor, ou use “Configuração (TI)”.</p>}
      </section>}

      {ativo && ativas.length === 0 && <section className="ficha-bloco of-vazio">
        <h2>Nenhum banco conectado</h2>
        <p>Clique em “Conectar banco”, escolha a instituição e autorize no app do banco. As contas aparecem aqui logo depois.</p>
      </section>}

      <div className="of-conexoes">
        {ativas.map(c => {
          const e = ESTADO[c.status] ?? { texto: c.status, tom: 'neutro' }
          const vencendo = c.consentimento_ate && (new Date(c.consentimento_ate).getTime() - Date.now()) < 15 * 864e5
          return <section key={c.id} className="ficha-bloco of-conexao" style={c.cor ? { ['--of-cor' as any]: c.cor } : undefined}>
            <header className="of-cabecalho">
              <Logo c={c} />
              <div className="of-nome"><h2>{c.banco}</h2>
                <p><span className={`of-estado ${e.tom}`}>{e.texto}</span>
                  {c.consentimento_ate && <> · autorização até {dataBR(c.consentimento_ate)}{vencendo && <strong className="of-vence"> (vence em breve)</strong>}</>}
                  {c.ultima_sincronizacao && <> · extrato lido em {dataBR(c.ultima_sincronizacao)}</>}</p>
                {c.mensagem && <p className="of-mensagem">{c.mensagem}</p>}
              </div>
              <div className="botoes">
                {podeAlterar && c.status === 'CONECTADA' && <button className="pequeno" onClick={() => acao(`conexoes/${c.id}/sincronizar`, {}, r => `${r.importadas} lançamento(s) do extrato trazidos para a conciliação.`)}>Atualizar extrato</button>}
                {podeConectar && (c.status !== 'CONECTADA' || vencendo) && <button className="pequeno primario" onClick={() => renovar(c.id)}>Renovar autorização</button>}
                {podeConectar && <button className="pequeno perigo" onClick={async () => (await confirmar(`Desconectar ${c.banco}? A autorização é revogada e o ERP para de ler as contas deste banco.`)) && acao(`conexoes/${c.id}/desconectar`, {}, () => `${c.banco} desconectado.`)}>Desconectar</button>}
              </div>
            </header>
            <ul className="of-contas">{c.contas.map((x: any) => <li key={x.id}>
              <div><strong>{x.nome}</strong><small>{TIPO_CONTA[x.tipo] ?? x.tipo ?? 'Conta'}{x.numero && ` · ${x.numero}`}</small></div>
              <div className="of-saldo">{x.saldo != null ? brl(x.saldo) : '—'}<small>saldo</small></div>
              <label className="of-vinculo">Entra no ERP como
                <select value={x.conta_bancaria_id ?? ''} disabled={!podeAlterar} onChange={ev => acao(`contas/${x.id}/vincular`, { conta_bancaria_id: ev.target.value ? Number(ev.target.value) : null })}>
                  <option value="">Não usar no ERP</option>{contasErp.map(k => <option key={k.id} value={k.id}>{k.descricao}</option>)}</select></label>
            </li>)}
              {c.contas.length === 0 && <li className="ficha-vazio">O banco ainda não enviou as contas. Tente “Atualizar extrato” em alguns minutos.</li>}</ul>
            {c.conectado_por && <p className="of-rodape">Conectado por {c.conectado_por} em {dataBR(c.conectado_em)}</p>}
          </section>
        })}
      </div>

      {antigas.length > 0 && <section className="ficha-bloco">
        <header><h2>Conexões encerradas <span className="contagem">{antigas.length}</span></h2>
          <button className="pequeno" onClick={() => setHistorico(!historico)}>{historico ? 'Ocultar' : 'Mostrar'}</button></header>
        {historico && <ul className="of-historico">{antigas.map(c => <li key={c.id}><Logo c={c} /><span><strong>{c.banco}</strong> · {(ESTADO[c.status] ?? { texto: c.status }).texto}
          {c.mensagem && ` · ${c.mensagem}`}</span></li>)}</ul>}
      </section>}

      {form && <Modal titulo={ativo ? 'Configuração do Open Finance' : 'Ativar Open Finance'} onFechar={() => setForm(null)}>
        <p className="muted">Use as credenciais da conta da empresa no Pluggy (Dashboard do Pluggy → Applications). Elas ficam guardadas cifradas.</p>
        <div className="form">
          <label className="span2">Ambiente<select value={form.ambiente} onChange={e => setForm({ ...form, ambiente: e.target.value })}>
            <option value="SANDBOX">Teste (bancos de teste)</option><option value="PRODUCAO">Produção (bancos reais)</option></select></label>
          <label className="span2 check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativo</label>
          <label className="span2">clientId *<input value={form.client_id} onChange={e => setForm({ ...form, client_id: e.target.value })} /></label>
          <label className="span2">clientSecret *<input type="password" value={form.client_secret} placeholder={cfg?.segredos_cadastrados?.includes('client_secret') ? 'já cadastrado (vazio mantém)' : ''} onChange={e => setForm({ ...form, client_secret: e.target.value })} /></label>
        </div>
        <details className="secao"><summary>Opções avançadas</summary>
          <div className="form" style={{ padding: '0 14px 14px' }}>
            <label className="span4">Segredo do webhook (opcional: avisos de autorização vencida em tempo real)<input type="password" value={form.segredo_webhook} placeholder={cfg?.segredos_cadastrados?.includes('segredo_webhook') ? 'já cadastrado (vazio mantém)' : ''} onChange={e => setForm({ ...form, segredo_webhook: e.target.value })} /></label>
            {cfg && <label className="span4">Endereço do webhook para cadastrar no Pluggy (cabeçalho X-Webhook-Secret)<input readOnly value={`${window.location.origin}/api${cfg.webhook}`} onFocus={e => e.target.select()} /></label>}
            <label className="span4">Script do Pluggy Connect<input value={form.connect_script_url} placeholder="padrão: widget oficial" onChange={e => setForm({ ...form, connect_script_url: e.target.value })} /></label>
            <label className="span4">URL da API<input value={form.base_url} placeholder="https://api.pluggy.ai" onChange={e => setForm({ ...form, base_url: e.target.value })} /></label>
          </div>
        </details>
        <div className="botoes"><button className="primario" onClick={salvarCfg}>{ativo ? 'Salvar' : 'Ativar'}</button></div>
      </Modal>}
    </>
  )
}

export default OpenFinance
