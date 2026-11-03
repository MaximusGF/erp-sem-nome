import { useCallback, useEffect, useState } from 'react'
import { api, baixar, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const CLASSE: Record<string, string> = {
  EMITIDO: 'ABERTO', EM_REMESSA: 'EM_APROVACAO', REGISTRADO: 'APROVADO', LIQUIDADO: 'BAIXADO', BAIXADO: '',
  REJEITADO: 'CANCELADO', CANCELADO: 'CANCELADO', BAIXA_SOLIC: 'EM_APROVACAO', ATIVA: 'ABERTO', CONCLUIDA: 'BAIXADO',
  REMOVIDA: 'CANCELADO', LIQUIDADA: 'BAIXADO', CANCELADA: 'CANCELADO',
}
const Marca = ({ e }: { e: string }) => <span className={`status ${CLASSE[e] ?? ''}`}>{rotuloCodigo(e)}</span>

async function tentar(acao: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await acao(); depois?.() } catch (e: any) { setErro(e.message) }
}

// Interleaved 2 of 5 (ITF), o código de barras do boleto Febraban
const ITF = ['nnwwn', 'wnnnw', 'nwnnw', 'wwnnn', 'nnwnw', 'wnwnn', 'nwwnn', 'nnnww', 'wnnwn', 'nwnwn']

export function CodigoBarras({ codigo, altura = 50 }: { codigo: string; altura?: number }) {
  if (!/^\d{44}$/.test(codigo)) return null
  const larguras: [number, boolean][] = []  // [largura, é barra]
  const fino = 1, grosso = 3
  ;['n', 'n', 'n', 'n'].forEach((_, i) => larguras.push([fino, i % 2 === 0]))
  for (let i = 0; i < codigo.length; i += 2) {
    const barras = ITF[Number(codigo[i])], espacos = ITF[Number(codigo[i + 1])]
    for (let k = 0; k < 5; k++) {
      larguras.push([barras[k] === 'w' ? grosso : fino, true])
      larguras.push([espacos[k] === 'w' ? grosso : fino, false])
    }
  }
  larguras.push([grosso, true], [fino, false], [fino, true])
  let x = 0
  const rects = larguras.map(([w, barra], i) => {
    const r = barra ? <rect key={i} x={x} y={0} width={w} height={altura} fill="#000" /> : null
    x += w
    return r
  })
  return <svg width={x} height={altura} viewBox={`0 0 ${x} ${altura}`} role="img" aria-label="Código de barras" style={{ background: '#fff' }}>{rects}</svg>
}

function useListas() {
  const [convenios, setConvenios] = useState<any[]>([])
  const [contas, setContas] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  const carregar = useCallback(() => { api<any[]>('/cobranca/convenios').then(setConvenios).catch(() => undefined) }, [])
  useEffect(() => {
    carregar()
    api<any[]>('/financeiro/contas').then(setContas).catch(() => undefined)
    api<any[]>('/filiais').then(setFiliais).catch(() => undefined)
  }, [carregar])
  return { convenios, contas, filiais, recarregarConvenios: carregar }
}

// ---- Convênios de cobrança ---------------------------------------------------------

export function ConveniosCobranca() {
  const { convenios, contas, filiais, recarregarConvenios } = useListas()
  const [editando, setEditando] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setEditando({ ...editando, [k]: v })
  const campo = (k: string, rotulo: string, span = 1, tipo = 'text') => (
    <label className={`span${span}`}>{rotulo}<input type={tipo} value={editando[k] ?? ''}
      onChange={e => set(k, tipo === 'number' ? Number(e.target.value) : e.target.value || (k === 'chave_pix' ? null : ''))} /></label>
  )
  return (
    <>
      <div className="topo">
        <h1>Convênios de cobrança</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button className="primario" onClick={() => setEditando({
            filial_id: filiais[0]?.id, conta_bancaria_id: contas.find(c => c.tipo !== 'CAIXA')?.id, codigo: '', descricao: '',
            codigo_banco: '237', nome_banco: 'BRADESCO', agencia: '', conta: '', conta_dv: '', carteira: '09', convenio_banco: '',
            layout: 'CNAB400', ambiente: 'HOMOLOGACAO', juros_mes: 2, multa_percentual: 2, dias_protesto: 0,
            chave_pix: null, nome_recebedor: '', cidade_recebedor: '', ativo: true })}>Novo convênio</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">A carteira contratada no banco: emite os boletos, troca os arquivos CNAB 400 e define onde o dinheiro
        cai. Campo livre homologado para Banco do Brasil (001, convênio de 7 dígitos) e Bradesco (237).</p>
      <div className="tabela">
        <table>
          <thead><tr><th>Código</th><th>Descrição</th><th>Banco</th><th>Ag./Conta</th><th>Carteira</th><th>Ambiente</th>
            <th className="num">Nosso nº</th><th className="num">Remessas</th><th>Pix</th><th></th></tr></thead>
          <tbody>
            {convenios.map(c => (
              <tr key={c.id}><td>{c.codigo}</td><td>{c.descricao}</td><td>{c.codigo_banco} {c.nome_banco}</td>
                <td>{c.agencia}/{c.conta}</td><td>{c.carteira}</td><td>{c.ambiente}</td>
                <td className="num">{c.nosso_numero_atual}</td><td className="num">{c.sequencial_remessa}</td>
                <td>{c.chave_pix ? 'sim' : '—'}</td>
                <td className="acoes"><button className="pequeno" onClick={() => setEditando(c)}>Editar</button></td></tr>
            ))}
          </tbody>
        </table>
        {convenios.length === 0 && <div className="vazio">Nenhum convênio de cobrança.</div>}
      </div>
      {editando && (
        <Modal titulo={editando.id ? `Convênio ${editando.codigo}` : 'Novo convênio de cobrança'} onFechar={() => setEditando(null)} largo>
          <div className="form">
            {campo('codigo', 'Código')}{campo('descricao', 'Descrição', 3)}
            <label className="span1">Banco<select value={editando.codigo_banco} onChange={e => set('codigo_banco', e.target.value)}>
              <option value="237">237 Bradesco</option><option value="001">001 Banco do Brasil</option></select></label>
            {campo('nome_banco', 'Nome do banco')}
            <label className="span1">Filial<select value={editando.filial_id} onChange={e => set('filial_id', Number(e.target.value))}>
              {filiais.map(f => <option key={f.id} value={f.id}>{f.codigo}</option>)}</select></label>
            <label className="span1">Conta do ERP<select value={editando.conta_bancaria_id} onChange={e => set('conta_bancaria_id', Number(e.target.value))}>
              {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
            {campo('agencia', 'Agência')}{campo('conta', 'Conta')}{campo('conta_dv', 'DV')}{campo('carteira', 'Carteira')}
            {campo('convenio_banco', 'Convênio / código do beneficiário', 2)}
            <label className="span1">Ambiente<select value={editando.ambiente} onChange={e => set('ambiente', e.target.value)}>
              <option>HOMOLOGACAO</option><option>PRODUCAO</option></select></label>
            {campo('juros_mes', 'Juros % a.m.', 1, 'number')}{campo('multa_percentual', 'Multa %', 1, 'number')}
            {campo('dias_protesto', 'Protestar após (dias)', 1, 'number')}
            {campo('chave_pix', 'Chave Pix (cobrança)', 2)}{campo('nome_recebedor', 'Nome no Pix')}{campo('cidade_recebedor', 'Cidade no Pix')}
          </div>
          <div className="botoes">
            <button onClick={() => setEditando(null)}>Fechar</button>
            <button className="primario" onClick={() => tentar(() => editando.id
              ? api(`/cobranca/convenios/${editando.id}`, { method: 'PUT', body: editando })
              : api('/cobranca/convenios', { body: editando }), setErro, () => { setEditando(null); recarregarConvenios() })}>Salvar</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Boletos, remessas e retornos (ERP-0106) --------------------------------------------

export function Boletos() {
  const { convenios } = useListas()
  const [convenio, setConvenio] = useState<number | null>(null)
  const [estado, setEstado] = useState('')
  const [boletos, setBoletos] = useState<any[]>([])
  const [remessas, setRemessas] = useState<any[]>([])
  const [retornos, setRetornos] = useState<any[]>([])
  const [titulos, setTitulos] = useState<any[]>([])
  const [emitir, setEmitir] = useState<any | null>(null)
  const [ver, setVer] = useState<any | null>(null)
  const [leitura, setLeitura] = useState<any | null>(null)
  const [linha, setLinha] = useState('')
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const atual = convenio ?? convenios[0]?.id ?? null
  const conv = convenios.find(c => c.id === atual)

  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (atual) qs.set('convenio_id', String(atual))
    if (estado) qs.set('estado', estado)
    api<any[]>(`/cobranca/boletos?${qs}`).then(setBoletos).catch(e => setErro(e.message))
    api<any[]>('/cobranca/remessas').then(setRemessas).catch(() => undefined)
    api<any[]>('/cobranca/retornos').then(setRetornos).catch(() => undefined)
  }, [atual, estado])
  useEffect(carregar, [carregar])

  const importar = (arquivo: File) => {
    const form = new FormData(); form.append('arquivo', arquivo)
    tentar(async () => {
      const r = await api<any>(`/cobranca/convenios/${atual}/retorno`, { form })
      setMsg(`Retorno: ${r.registros} registros, ${r.liquidados} liquidados (${brl(r.valor_liquidado)}), ${r.rejeitados} rejeitados, ${r.nao_localizados} não localizados.`)
    }, setErro, carregar)
  }
  const simular = (b: any, ocorrencia: string) => tentar(async () => {
    const r = await api<any>(`/cobranca/convenios/${atual}/retorno-simulado`, { body: [{ boleto_id: b.id, ocorrencia, tarifa: ocorrencia === '06' ? 2.5 : 0 }] })
    setMsg(`Retorno simulado: ${JSON.parse(r.detalhes).map((d: any) => d.resultado).join('; ')}`)
  }, setErro, carregar)

  return (
    <>
      <div className="topo">
        <h1>Boletos de cobrança</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setLeitura({})}>Ler boleto a pagar</button>
          <button disabled={!atual} onClick={() => tentar(async () => {
            const r = await api<any>(`/cobranca/convenios/${atual}/remessa`, { method: 'POST' })
            setMsg(`Remessa ${r.sequencial} gerada com ${r.quantidade} registro(s).`)
          }, setErro, carregar)}>Gerar remessa</button>
          <label className="botao">Importar retorno<input type="file" hidden onChange={e => e.target.files?.[0] && importar(e.target.files[0])} /></label>
          <button className="primario" disabled={!atual} onClick={() => {
            setEmitir({ titulo_id: null, com_pix: false })
            api<any[]>('/financeiro/titulos?tipo=RECEBER&status=PENDENTE').then(ts => setTitulos(ts.filter(t => !t.adiantamento)))
          }}>Emitir boleto</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">Emitir e registrar não é receber: o título só baixa quando o retorno do banco traz a liquidação.
        Uma liquidação nunca baixa duas vezes.</p>
      <div className="filtros">
        <label className="campo">Convênio<select value={atual ?? ''} onChange={e => setConvenio(Number(e.target.value))}>
          {convenios.map(c => <option key={c.id} value={c.id}>{c.codigo} · {c.descricao}</option>)}</select></label>
        <label className="campo">Situação<select value={estado} onChange={e => setEstado(e.target.value)}>
          <option value="">Todas</option>{['EMITIDO', 'EM_REMESSA', 'REGISTRADO', 'LIQUIDADO', 'BAIXA_SOLIC', 'BAIXADO', 'REJEITADO', 'CANCELADO'].map(x => <option key={x}>{x}</option>)}</select></label>
      </div>
      <div className="tabela">
        <table>
          <thead><tr><th>Nosso número</th><th>Pagador</th><th>Documento</th><th>Vencimento</th><th className="num">Valor</th>
            <th>Situação</th><th>Última ocorrência</th><th></th></tr></thead>
          <tbody>
            {boletos.map(b => (
              <tr key={b.id}><td>{b.nosso_numero}</td><td>{b.pagador}</td><td>{b.documento}</td><td>{dataBR(b.vencimento)}</td>
                <td className="num">{brl(b.valor)}</td><td><Marca e={b.estado} /></td><td className="muted">{b.ocorrencia ?? ''}</td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => setVer(b)}>Ver</button>
                  {['EMITIDO', 'REGISTRADO'].includes(b.estado) && <button className="pequeno" onClick={() => tentar(() => api(`/cobranca/boletos/${b.id}/baixa`, { method: 'POST' }), setErro, carregar)}>Pedir baixa</button>}
                  {conv?.ambiente === 'HOMOLOGACAO' && b.estado === 'EM_REMESSA' && <button className="pequeno" onClick={() => simular(b, '02')}>Simular registro</button>}
                  {conv?.ambiente === 'HOMOLOGACAO' && b.estado === 'REGISTRADO' && <button className="pequeno" onClick={() => simular(b, '06')}>Simular pagamento</button>}
                </td></tr>
            ))}
          </tbody>
        </table>
        {boletos.length === 0 && <div className="vazio">Nenhum boleto.</div>}
      </div>
      <div className="grade2" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16, marginTop: 16 }}>
        <div>
          <h2>Remessas</h2>
          <div className="tabela"><table>
            <thead><tr><th>Seq.</th><th>Arquivo</th><th className="num">Registros</th><th>Situação</th><th></th></tr></thead>
            <tbody>{remessas.map(r => (
              <tr key={r.id}><td>{r.sequencial}</td><td>{r.nome_arquivo}</td><td className="num">{r.quantidade}</td><td>{r.estado}</td>
                <td className="acoes"><button className="pequeno" onClick={() => baixar(`/cobranca/remessas/${r.id}/arquivo`)}>Baixar</button>
                  {r.estado === 'GERADA' && <button className="pequeno" onClick={() => tentar(() => api(`/cobranca/remessas/${r.id}/transmitida`, { method: 'POST' }), setErro, carregar)}>Marcar enviada</button>}</td></tr>
            ))}</tbody>
          </table></div>
        </div>
        <div>
          <h2>Retornos</h2>
          <div className="tabela"><table>
            <thead><tr><th>Arquivo</th><th className="num">Registros</th><th className="num">Liquidados</th><th className="num">Valor</th><th className="num">Rejeitados</th></tr></thead>
            <tbody>{retornos.map(r => (
              <tr key={r.id}><td>{r.nome_arquivo}</td><td className="num">{r.registros}</td><td className="num">{r.liquidados}</td>
                <td className="num">{brl(r.valor_liquidado)}</td><td className="num">{r.rejeitados}</td></tr>
            ))}</tbody>
          </table></div>
        </div>
      </div>

      {emitir && (
        <Modal titulo="Emitir boleto" onFechar={() => setEmitir(null)}>
          <div className="form">
            <label className="span4">Título a receber<select value={emitir.titulo_id ?? ''} onChange={e => setEmitir({ ...emitir, titulo_id: Number(e.target.value) })}>
              <option value="">Escolha…</option>
              {titulos.map(t => <option key={t.id} value={t.id}>{t.parceiro_nome} · {t.prefixo}{t.numero}/{t.parcela} · venc. {dataBR(t.vencimento)} · {brl(t.saldo)}</option>)}
            </select></label>
            <label className="check"><input type="checkbox" checked={emitir.com_pix} onChange={e => setEmitir({ ...emitir, com_pix: e.target.checked })} />Boleto híbrido (com Pix copia e cola)</label>
          </div>
          <div className="botoes">
            <button onClick={() => setEmitir(null)}>Fechar</button>
            <button className="primario" disabled={!emitir.titulo_id} onClick={() => tentar(async () => {
              const b = await api<any>('/cobranca/boletos', { body: { convenio_id: atual, ...emitir } }); setEmitir(null); setVer(b)
            }, setErro, carregar)}>Emitir</button>
          </div>
        </Modal>
      )}
      {ver && (
        <Modal titulo={`Boleto ${ver.nosso_numero}`} onFechar={() => setVer(null)} largo>
          <p><strong>{ver.pagador}</strong> · {ver.documento} · vencimento {dataBR(ver.vencimento)} · {brl(ver.valor)} <Marca e={ver.estado} /></p>
          <p style={{ fontFamily: 'monospace', fontSize: 16 }}>{ver.linha_digitavel}</p>
          <CodigoBarras codigo={ver.codigo_barras} />
          {ver.pix_copia_cola && <>
            <h3>Pix copia e cola</h3>
            <textarea readOnly value={ver.pix_copia_cola} rows={3} style={{ width: '100%', fontFamily: 'monospace' }} />
          </>}
          <div className="botoes"><button onClick={() => navigator.clipboard?.writeText(ver.linha_digitavel)}>Copiar linha digitável</button></div>
        </Modal>
      )}
      {leitura && (
        <Modal titulo="Ler boleto a pagar" onFechar={() => setLeitura(null)}>
          <p className="muted">Cole a linha digitável (47 dígitos) ou o código de barras (44). Os dígitos verificadores são conferidos.</p>
          <div className="form"><label className="span4">Linha digitável<input value={linha} onChange={e => setLinha(e.target.value)} /></label></div>
          <div className="botoes"><button className="primario" onClick={() => tentar(async () => setLeitura(await api('/cobranca/ler-boleto', { body: { linha } })), setErro)}>Conferir</button></div>
          {leitura.banco && <p>Banco <strong>{leitura.banco}</strong> · valor <strong>{brl(leitura.valor)}</strong> · vencimento <strong>{dataBR(leitura.vencimento) || 'sem vencimento'}</strong></p>}
        </Modal>
      )}
    </>
  )
}

// ---- Pix cobrança (ERP-0107) -----------------------------------------------------------

export function PixCobranca() {
  const { convenios } = useListas()
  const [lista, setLista] = useState<any[]>([])
  const [titulos, setTitulos] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [ver, setVer] = useState<any | null>(null)
  const [confirmar, setConfirmar] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/cobranca/pix').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo">
        <h1>Recebimento Pix</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button className="primario" onClick={() => {
            setNovo({ convenio_id: convenios.find(c => c.chave_pix)?.id, titulo_id: null, validade_horas: 24 })
            api<any[]>('/financeiro/titulos?tipo=RECEBER&status=PENDENTE').then(ts => setTitulos(ts.filter(t => !t.adiantamento)))
          }}>Nova cobrança Pix</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">O BR Code identifica o título pelo txid. O pagamento chega pelo webhook do PSP
        (<code>POST /api/v1/cobranca/pix/webhook</code>, credencial com escopo <code>cobranca.pix</code>) ou é confirmado
        aqui com o endToEndId do comprovante. O mesmo endToEndId nunca baixa duas vezes.</p>
      <div className="tabela">
        <table>
          <thead><tr><th>txid</th><th>Título</th><th className="num">Valor</th><th>Expira</th><th>Situação</th><th>endToEndId</th><th>Observação</th><th></th></tr></thead>
          <tbody>
            {lista.map(p => (
              <tr key={p.id}><td>{p.txid}</td><td>{p.titulo_id}</td><td className="num">{brl(p.valor)}</td>
                <td>{new Date(p.expira_em).toLocaleString('pt-BR')}</td><td><Marca e={p.estado} /></td>
                <td className="muted">{p.e2e_id ?? ''}</td><td className="muted">{p.observacao ?? ''}</td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => setVer(p)}>Copia e cola</button>
                  {p.estado === 'ATIVA' && <>
                    <button className="pequeno" onClick={() => setConfirmar({ id: p.id, e2e_id: '', valor: p.valor })}>Confirmar</button>
                    <button className="pequeno" onClick={() => tentar(() => api(`/cobranca/pix/${p.id}/remover`, { method: 'POST' }), setErro, carregar)}>Remover</button>
                  </>}
                </td></tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhuma cobrança Pix.</div>}
      </div>
      {novo && (
        <Modal titulo="Nova cobrança Pix" onFechar={() => setNovo(null)}>
          <div className="form">
            <label className="span2">Convênio (chave)<select value={novo.convenio_id ?? ''} onChange={e => setNovo({ ...novo, convenio_id: Number(e.target.value) })}>
              {convenios.filter(c => c.chave_pix).map(c => <option key={c.id} value={c.id}>{c.codigo} · {c.chave_pix}</option>)}</select></label>
            <label className="span2">Validade (horas)<input type="number" value={novo.validade_horas} onChange={e => setNovo({ ...novo, validade_horas: Number(e.target.value) })} /></label>
            <label className="span4">Título<select value={novo.titulo_id ?? ''} onChange={e => setNovo({ ...novo, titulo_id: Number(e.target.value) })}>
              <option value="">Escolha…</option>
              {titulos.map(t => <option key={t.id} value={t.id}>{t.parceiro_nome} · {t.prefixo}{t.numero}/{t.parcela} · {brl(t.saldo)}</option>)}</select></label>
          </div>
          <div className="botoes">
            <button onClick={() => setNovo(null)}>Fechar</button>
            <button className="primario" disabled={!novo.titulo_id || !novo.convenio_id} onClick={() => tentar(async () => {
              const p = await api<any>('/cobranca/pix', { body: novo }); setNovo(null); setVer(p)
            }, setErro, carregar)}>Gerar</button>
          </div>
        </Modal>
      )}
      {ver && (
        <Modal titulo={`Pix ${ver.txid}`} onFechar={() => setVer(null)}>
          <textarea readOnly value={ver.copia_cola} rows={4} style={{ width: '100%', fontFamily: 'monospace' }} />
          <div className="botoes"><button onClick={() => navigator.clipboard?.writeText(ver.copia_cola)}>Copiar</button></div>
        </Modal>
      )}
      {confirmar && (
        <Modal titulo="Confirmar recebimento Pix" onFechar={() => setConfirmar(null)} estreito>
          <div className="form">
            <label className="span4">endToEndId do comprovante<input value={confirmar.e2e_id} onChange={e => setConfirmar({ ...confirmar, e2e_id: e.target.value })} /></label>
            <label className="span2">Valor recebido<input type="number" step="0.01" value={confirmar.valor} onChange={e => setConfirmar({ ...confirmar, valor: Number(e.target.value) })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/cobranca/pix/${confirmar.id}/confirmar`, {
            body: { e2e_id: confirmar.e2e_id, valor: confirmar.valor } }), setErro, () => { setConfirmar(null); carregar() })}>Confirmar e baixar</button></div>
        </Modal>
      )}
    </>
  )
}

// ---- Cartões e adquirentes (ERP-0108) --------------------------------------------------

export function Cartoes() {
  const { contas } = useListas()
  const [adquirentes, setAdquirentes] = useState<any[]>([])
  const [vendas, setVendas] = useState<any[]>([])
  const [agenda, setAgenda] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [titulos, setTitulos] = useState<any[]>([])
  const [adq, setAdq] = useState<any | null>(null)
  const [venda, setVenda] = useState<any | null>(null)
  const [liquidar, setLiquidar] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/cobranca/adquirentes').then(setAdquirentes).catch(e => setErro(e.message))
    api<any[]>('/cobranca/cartoes/vendas').then(setVendas).catch(() => undefined)
    api<any[]>('/cobranca/cartoes/agenda').then(setAgenda).catch(() => undefined)
  }, [])
  useEffect(() => { carregar(); api<any[]>('/cadastros/parceiros?eh_cliente=true').then(setParceiros).catch(() => undefined) }, [carregar])
  const nomeAdq = (id: number) => adquirentes.find(a => a.id === id)?.nome ?? id
  return (
    <>
      <div className="topo">
        <h1>Cartões e adquirentes</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setAdq({ parceiro_id: parceiros[0]?.id, conta_bancaria_id: contas[0]?.id, nome: '', taxa_debito: 1.5,
            taxa_credito: 3, taxa_parcelado: 4, prazo_debito: 1, prazo_credito: 30, ativo: true })}>Nova adquirente</button>
          <button className="primario" disabled={!adquirentes.length} onClick={() => {
            setVenda({ adquirente_id: adquirentes[0]?.id, titulo_id: null, modalidade: 'CREDITO', bandeira: 'VISA', parcelas: 1, nsu: '', autorizacao: '', data_venda: hoje() })
            api<any[]>('/financeiro/titulos?tipo=RECEBER&status=PENDENTE').then(ts => setTitulos(ts.filter(t => !t.adiantamento && t.origem !== 'CARTAO')))
          }}>Registrar venda no cartão</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">Na venda, o título do cliente é substituído por recebíveis contra a adquirente (um por parcela). O caixa
        só recebe no repasse; a taxa entra como desconto na baixa. Crédito que não confere com o esperado é recusado.</p>
      <h2>Agenda de recebíveis</h2>
      <div className="tabela"><table>
        <thead><tr><th>Data</th><th>Adquirente</th><th className="num">Recebíveis</th><th className="num">Bruto</th><th className="num">Taxa</th><th className="num">Líquido</th><th></th></tr></thead>
        <tbody>{agenda.map(a => (
          <tr key={`${a.data}-${a.adquirente_id}`}><td>{dataBR(a.data)}</td><td>{nomeAdq(a.adquirente_id)}</td><td className="num">{a.recebiveis}</td>
            <td className="num">{brl(a.bruto)}</td><td className="num">{brl(a.taxa)}</td><td className="num"><strong>{brl(a.liquido)}</strong></td>
            <td className="acoes"><button className="pequeno" onClick={() => setLiquidar({ adquirente_id: a.adquirente_id, data_vencimento: a.data, data_credito: hoje(), valor_creditado: a.liquido })}>Conciliar repasse</button></td></tr>
        ))}</tbody>
      </table>{agenda.length === 0 && <div className="vazio">Nenhum recebível a vencer.</div>}</div>
      <h2 style={{ marginTop: 16 }}>Vendas</h2>
      <div className="tabela"><table>
        <thead><tr><th>Data</th><th>Adquirente</th><th>Bandeira</th><th>Modalidade</th><th>NSU</th><th className="num">Bruto</th><th className="num">Taxa</th><th className="num">Líquido</th><th>Situação</th><th></th></tr></thead>
        <tbody>{vendas.map(v => (
          <tr key={v.id}><td>{dataBR(v.data_venda)}</td><td>{nomeAdq(v.adquirente_id)}</td><td>{v.bandeira}</td><td>{v.modalidade} {v.parcelas}x</td>
            <td>{v.nsu}</td><td className="num">{brl(v.valor_bruto)}</td><td className="num">{brl(v.valor_taxa)}</td><td className="num">{brl(v.valor_liquido)}</td>
            <td><Marca e={v.estado} /></td>
            <td className="acoes">{v.estado === 'ATIVA' && <button className="pequeno" onClick={async () => {
              const motivo = await pedirTexto('Motivo do cancelamento'); if (motivo) tentar(() => api(`/cobranca/cartoes/vendas/${v.id}/cancelar`, { body: { motivo } }), setErro, carregar)
            }}>Cancelar</button>}</td></tr>
        ))}</tbody>
      </table></div>
      <h2 style={{ marginTop: 16 }}>Adquirentes</h2>
      <div className="tabela"><table>
        <thead><tr><th>Nome</th><th className="num">Débito</th><th className="num">Crédito</th><th className="num">Parcelado</th><th>Prazos</th><th></th></tr></thead>
        <tbody>{adquirentes.map(a => (
          <tr key={a.id}><td>{a.nome}</td><td className="num">{Number(a.taxa_debito)}%</td><td className="num">{Number(a.taxa_credito)}%</td>
            <td className="num">{Number(a.taxa_parcelado)}%</td><td>D+{a.prazo_debito} / C+{a.prazo_credito}</td>
            <td className="acoes"><button className="pequeno" onClick={() => setAdq(a)}>Editar</button></td></tr>
        ))}</tbody>
      </table></div>

      {adq && (
        <Modal titulo={adq.id ? adq.nome : 'Nova adquirente'} onFechar={() => setAdq(null)}>
          <div className="form">
            <label className="span2">Nome<input value={adq.nome} onChange={e => setAdq({ ...adq, nome: e.target.value })} /></label>
            <label className="span2">Parceiro (recebíveis)<select value={adq.parceiro_id} onChange={e => setAdq({ ...adq, parceiro_id: Number(e.target.value) })}>
              {parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
            <label className="span2">Conta do repasse<select value={adq.conta_bancaria_id} onChange={e => setAdq({ ...adq, conta_bancaria_id: Number(e.target.value) })}>
              {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
            {(['taxa_debito', 'taxa_credito', 'taxa_parcelado', 'prazo_debito', 'prazo_credito'] as const).map(k => (
              <label key={k} className="span1">{k.replace('_', ' ')}<input type="number" step="0.01" value={adq[k]} onChange={e => setAdq({ ...adq, [k]: Number(e.target.value) })} /></label>
            ))}
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(() => adq.id
            ? api(`/cobranca/adquirentes/${adq.id}`, { method: 'PUT', body: adq }) : api('/cobranca/adquirentes', { body: adq }),
          setErro, () => { setAdq(null); carregar() })}>Salvar</button></div>
        </Modal>
      )}
      {venda && (
        <Modal titulo="Venda no cartão" onFechar={() => setVenda(null)}>
          <div className="form">
            <label className="span4">Título do cliente<select value={venda.titulo_id ?? ''} onChange={e => setVenda({ ...venda, titulo_id: Number(e.target.value) })}>
              <option value="">Escolha…</option>{titulos.map(t => <option key={t.id} value={t.id}>{t.parceiro_nome} · {t.prefixo}{t.numero}/{t.parcela} · {brl(t.saldo)}</option>)}</select></label>
            <label className="span2">Adquirente<select value={venda.adquirente_id} onChange={e => setVenda({ ...venda, adquirente_id: Number(e.target.value) })}>
              {adquirentes.map(a => <option key={a.id} value={a.id}>{a.nome}</option>)}</select></label>
            <label className="span1">Modalidade<select value={venda.modalidade} onChange={e => setVenda({ ...venda, modalidade: e.target.value, parcelas: 1 })}>
              <option>CREDITO</option><option>DEBITO</option></select></label>
            <label className="span1">Parcelas<input type="number" min={1} disabled={venda.modalidade === 'DEBITO'} value={venda.parcelas} onChange={e => setVenda({ ...venda, parcelas: Number(e.target.value) })} /></label>
            <label className="span1">Bandeira<input value={venda.bandeira} onChange={e => setVenda({ ...venda, bandeira: e.target.value })} /></label>
            <label className="span1">NSU<input value={venda.nsu} onChange={e => setVenda({ ...venda, nsu: e.target.value })} /></label>
            <label className="span1">Autorização<input value={venda.autorizacao} onChange={e => setVenda({ ...venda, autorizacao: e.target.value })} /></label>
            <label className="span1">Data<input type="date" value={venda.data_venda} onChange={e => setVenda({ ...venda, data_venda: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" disabled={!venda.titulo_id || !venda.nsu} onClick={() => tentar(() => api('/cobranca/cartoes/vendas', { body: venda }),
            setErro, () => { setVenda(null); carregar() })}>Registrar</button></div>
        </Modal>
      )}
      {liquidar && (
        <Modal titulo="Conciliar repasse da adquirente" onFechar={() => setLiquidar(null)} estreito>
          <div className="form">
            <label className="span2">Data do crédito<input type="date" value={liquidar.data_credito} onChange={e => setLiquidar({ ...liquidar, data_credito: e.target.value })} /></label>
            <label className="span2">Valor creditado no extrato<input type="number" step="0.01" value={liquidar.valor_creditado} onChange={e => setLiquidar({ ...liquidar, valor_creditado: Number(e.target.value) })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(async () => {
            const r = await api<any>('/cobranca/cartoes/liquidar', { body: liquidar })
            setMsg(`${r.recebiveis} recebível(is) baixados: esperado ${brl(r.esperado)}, creditado ${brl(r.creditado)}.`); setLiquidar(null)
          }, setErro, carregar)}>Baixar recebíveis</button></div>
        </Modal>
      )}
    </>
  )
}
