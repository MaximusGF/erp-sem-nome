import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR } from '../api'
import Modal from '../components/Modal'
import { Link } from 'react-router-dom'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}

const VAZIO = { vinculo: 'convenio_id', alvo: '', canal: 'SFTP', ambiente: 'HOMOLOGACAO', host: '', porta: 22, usuario: '', impressao_servidor: '',
  diretorio_remessa: '', diretorio_retorno: '', base_url: '', token_url: '', client_id: '', escopos: '', conta_externa: '', mapeamentos: '{}',
  senha: '', chave_privada: '', client_secret: '', certificado_pem: '', chave_pem: '', ativo: true }

export default function CanaisBancarios() {
  const [lista, setLista] = useState<any[]>([])
  const [conv, setConv] = useState<any[]>([])
  const [convCob, setConvCob] = useState<any[]>([])
  const [contas, setContas] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [trilha, setTrilha] = useState<any | null>(null)
  const [boletos, setBoletos] = useState<any[] | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const carregar = useCallback(() => { api<any[]>('/bancario/canais/credenciais').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => {
    carregar()
    api<any[]>('/bancario/convenios').then(setConv).catch(() => undefined)
    api<any[]>('/cobranca/convenios').then(setConvCob).catch(() => undefined)
    api<any[]>('/financeiro/contas').then(setContas).catch(() => undefined)
  }, [carregar])
  const nomeVinculo = (c: any) => c.convenio_id ? `Pagamentos: ${conv.find(x => x.id === c.convenio_id)?.descricao ?? c.convenio_id}`
    : c.convenio_cobranca_id ? `Cobrança: ${convCob.find(x => x.id === c.convenio_cobranca_id)?.descricao ?? c.convenio_cobranca_id}`
      : `Conta: ${contas.find(x => x.id === c.conta_bancaria_id)?.descricao ?? c.conta_bancaria_id}`
  const salvar = () => tentar(() => {
    let mapeamentos: any
    try { mapeamentos = JSON.parse(form.mapeamentos || '{}') } catch { throw new Error('Mapeamentos: JSON inválido') }
    const corpo: any = { canal: form.canal, ambiente: form.ambiente, ativo: form.ativo, mapeamentos }
    for (const k of ['host', 'usuario', 'impressao_servidor', 'diretorio_remessa', 'diretorio_retorno', 'base_url', 'token_url', 'client_id', 'escopos', 'conta_externa',
      'senha', 'chave_privada', 'client_secret', 'certificado_pem', 'chave_pem']) corpo[k] = form[k] || null
    corpo.porta = form.porta ? Number(form.porta) : null
    if (!form.id) corpo[form.vinculo] = Number(form.alvo)
    return api(form.id ? `/bancario/canais/credenciais/${form.id}` : '/bancario/canais/credenciais', { method: form.id ? 'PUT' : 'POST', body: corpo })
  }, setErro, () => { setForm(null); carregar() })
  const campo = (k: string, rotulo: string, extra: any = {}) => <label key={k} className={extra.span ?? ''}>{rotulo}
    {extra.area ? <textarea rows={3} value={form[k]} placeholder={extra.ph} onChange={e => setForm({ ...form, [k]: e.target.value })} />
      : <input type={extra.tipo ?? 'text'} value={form[k]} placeholder={extra.ph} onChange={e => setForm({ ...form, [k]: e.target.value })} />}</label>
  return (
    <>
      <div className="topo"><h1>Canais com o banco</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <label className="botao">Ler boleto (PDF ou texto)<input type="file" hidden accept=".pdf,.txt" onChange={e => {
            const a = e.target.files?.[0]; if (!a) return
            const fd = new FormData(); fd.append('arquivo', a)
            tentar(async () => setBoletos(await api('/bancario/canais/boletos/ler', { form: fd })), setErro)
          }} /></label>
          <button className="primario" onClick={() => setForm({ ...VAZIO })}>Novo canal</button></div></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">PASTA (VAN ou diretório compartilhado) e SFTP entregam a remessa e coletam os retornos sozinhos (agendador). API usa OAuth2 com mTLS
        opcional: pagamentos Pix/boleto/TED por API e cobrança Pix dinâmica pelo padrão do Banco Central. AGREGADOR traz o extrato por Open Finance para a
        conciliação. Senhas, chaves e certificados ficam cifrados e nunca voltam para a tela.</p>
      <div className="tabela"><table>
        <thead><tr><th>Vínculo</th><th>Canal</th><th>Ambiente</th><th>Destino</th><th>Segredos</th><th>Último teste</th><th></th></tr></thead>
        <tbody>{lista.map(c => <tr key={c.id}><td>{nomeVinculo(c)}</td><td>{c.canal}{!c.ativo && ' (inativo)'}</td><td>{c.ambiente}</td>
          <td>{c.canal === 'PASTA' ? c.diretorio_remessa : c.canal === 'SFTP' ? `${c.usuario}@${c.host}` : c.base_url}</td>
          <td>{c.segredos_cadastrados.join(', ') || '—'}</td>
          <td>{c.testado_em ? <span className={c.teste_ok ? 'status FATURADO' : 'status CANCELADO'}>{c.teste_ok ? 'OK' : 'falhou'}</span> : '—'} <span className="muted">{c.ultima_mensagem}</span></td>
          <td className="acoes">
            <button className="pequeno" onClick={() => tentar(() => api(`/bancario/canais/credenciais/${c.id}/testar`, { method: 'POST' }), setErro, carregar)}>Testar</button>
            {['PASTA', 'SFTP'].includes(c.canal) && <button className="pequeno" onClick={() => tentar(async () => { const r: any = await api(`/bancario/canais/credenciais/${c.id}/coletar-retornos`, { method: 'POST' }); setMsg(`${r.processados.length} retorno(s) processado(s)${r.erros.length ? `; ${r.erros.length} com erro` : ''}.`) }, setErro, carregar)}>Coletar retornos</button>}
            {c.canal === 'AGREGADOR' && <button className="pequeno" onClick={() => tentar(async () => { const r: any = await api(`/bancario/canais/credenciais/${c.id}/sincronizar`, { method: 'POST' }); setMsg(`${r.importadas} transação(ões) de ${dataBR(r.de)} a ${dataBR(r.ate)}.`) }, setErro, carregar)}>Sincronizar extrato</button>}
            <button className="pequeno" onClick={() => tentar(async () => setTrilha({ c, ...(await api(`/bancario/canais/credenciais/${c.id}/trilha`) as any) }), setErro)}>Trilha</button>
            <button className="pequeno" onClick={() => setForm({ ...VAZIO, ...Object.fromEntries(Object.entries(c).map(([k, v]) => [k, v ?? ''])), mapeamentos: JSON.stringify(c.mapeamentos, null, 2), senha: '', chave_privada: '', client_secret: '', certificado_pem: '', chave_pem: '' })}>Editar</button>
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum canal configurado: as remessas saem como arquivo para baixar e enviar pelo site do banco.</div>}</div>

      {boletos && <Modal estreito titulo="Boletos encontrados" onFechar={() => setBoletos(null)}>
        {boletos.map((b, i) => <div key={i} className="card" style={{ marginBottom: 8 }}>
          Banco {b.banco} · vencimento {dataBR(b.vencimento)} · <strong>{brl(b.valor)}</strong>
          <div style={{ fontFamily: 'monospace', fontSize: 12 }}>{b.linha_digitavel}</div>
          <p className="muted">Cole a linha na aba Integrações da ficha do título: o lote de pagamento usa o código de barras sozinho.</p></div>)}
      </Modal>}

      {trilha && <Modal titulo={`Trilha — ${nomeVinculo(trilha.c)}`} onFechar={() => setTrilha(null)} largo>
        <h3>Arquivos</h3>
        <div className="tabela"><table><thead><tr><th>Quando</th><th>Sentido</th><th>Arquivo</th><th>Protocolo</th><th>Resultado</th></tr></thead>
          <tbody>{trilha.arquivos.map((a: any) => <tr key={a.id}><td>{new Date(a.em).toLocaleString('pt-BR')}</td><td>{a.sentido}</td><td>{a.nome_arquivo}</td><td>{a.protocolo}</td><td>{a.sucesso ? 'ok' : 'erro'} · {a.mensagem}</td></tr>)}</tbody></table></div>
        <h3>Chamadas de API</h3>
        <div className="tabela"><table><thead><tr><th>Quando</th><th>Operação</th><th>Referência</th><th>Resultado</th></tr></thead>
          <tbody>{trilha.chamadas.map((a: any) => <tr key={a.id}><td>{new Date(a.em).toLocaleString('pt-BR')}</td><td>{a.operacao}</td><td>{a.referencia}</td>
            <td>{a.sucesso ? 'ok' : 'erro'} <span className="muted" style={{ fontSize: 11 }}>{(a.resposta || '').slice(0, 160)}</span></td></tr>)}</tbody></table></div>
      </Modal>}

      {form && <Modal titulo={form.id ? 'Canal' : 'Novo canal'} onFechar={() => setForm(null)} largo>
        <div className="form">
          {!form.id && <>
            <label>Vínculo<select value={form.vinculo} onChange={e => setForm({ ...form, vinculo: e.target.value, alvo: '' })}>
              <option value="convenio_id">Convênio de pagamento</option><option value="convenio_cobranca_id">Convênio de cobrança</option><option value="conta_bancaria_id">Conta (Open Finance)</option></select></label>
            <label className="span2">Qual<select value={form.alvo} onChange={e => setForm({ ...form, alvo: e.target.value })}><option value="">—</option>
              {(form.vinculo === 'convenio_id' ? conv : form.vinculo === 'convenio_cobranca_id' ? convCob : contas).map((x: any) => <option key={x.id} value={x.id}>{x.descricao}</option>)}</select></label></>}
          <label>Canal<select value={form.canal} onChange={e => setForm({ ...form, canal: e.target.value })}>{['PASTA', 'SFTP', 'API', 'AGREGADOR'].map(c => <option key={c}>{c}</option>)}</select></label>
          <label>Ambiente<select value={form.ambiente} onChange={e => setForm({ ...form, ambiente: e.target.value })}><option>HOMOLOGACAO</option><option>PRODUCAO</option></select></label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativo</label>
          {['PASTA', 'SFTP'].includes(form.canal) && <>{campo('diretorio_remessa', 'Pasta de remessa', { span: 'span2' })}{campo('diretorio_retorno', 'Pasta de retorno', { span: 'span2' })}</>}
          {form.canal === 'SFTP' && <>{campo('host', 'Servidor', { span: 'span2' })}{campo('porta', 'Porta', { tipo: 'number' })}{campo('usuario', 'Usuário')}
            {campo('impressao_servidor', 'Impressão digital do servidor (SHA256:…)', { span: 'span4' })}{campo('senha', 'Senha (vazio = manter)', { tipo: 'password', span: 'span2' })}
            {campo('chave_privada', 'Chave privada SSH (PEM, vazio = manter)', { area: true, span: 'span4' })}</>}
          {['API', 'AGREGADOR'].includes(form.canal) && <>{campo('base_url', 'URL base', { span: 'span2', ph: 'https://' })}{campo('token_url', 'URL do token OAuth2', { span: 'span2', ph: 'https://' })}
            {campo('client_id', 'Client ID', { span: 'span2' })}{campo('client_secret', 'Client secret (vazio = manter)', { tipo: 'password', span: 'span2' })}{campo('escopos', 'Escopos', { span: 'span2' })}
            {form.canal === 'AGREGADOR' && campo('conta_externa', 'Id da conta no agregador', { span: 'span2' })}
            {campo('certificado_pem', 'Certificado mTLS (PEM, vazio = manter)', { area: true, span: 'span2' })}{campo('chave_pem', 'Chave do certificado (PEM)', { area: true, span: 'span2' })}
            {campo('mapeamentos', 'Mapeamentos por operação (JSON: método, caminho, corpo, campos)', { area: true, span: 'span4' })}</>}
        </div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
      <section className="ficha-bloco" style={{ marginTop: 20 }}>
        <header><h2>Open Finance</h2></header>
        <p className="muted" style={{ margin: 0 }}>A conexão por Open Finance (escolher o banco, autorizar no app do banco e ficar conectado até
          desconectar) fica em <Link to="/bancario/open-finance">Bancos conectados</Link>.</p>
      </section>
    </>
  )
}
