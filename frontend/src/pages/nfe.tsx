import { useCallback, useEffect, useState } from 'react'
import { api, baixar, brl, dataBR } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const SITUACOES = ['GERADA', 'INDETERMINADA', 'AUTORIZADA', 'REJEITADA', 'DENEGADA', 'CANCELADA']  // claude-2 — sem resposta da SEFAZ

// ---- Monitor de NF-e ---------------------------------------------------------

export function MonitorNFe() {
  const { pode } = useAuth()
  const [linhas, setLinhas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ status: '', q: '' })
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [servico, setServico] = useState<any | null>(null)
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [eventos, setEventos] = useState<any[]>([])
  const [ocupado, setOcupado] = useState(false)
  const podeTransmitir = pode('FIS_NFE', 'transmitir')
  const podeCancelar = pode('FIS_NFE', 'cancelar')

  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (filtro.status) qs.set('status', filtro.status)
    if (filtro.q) qs.set('q', filtro.q)
    api(`/fiscal/nfe?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [filtro])

  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { api('/fiscal/nfe/status-servico').then(setServico).catch(() => setServico(null)) }, [])

  const executar = async (fn: () => Promise<any>, mensagem?: string) => {
    setOcupado(true); setErro(''); setOk('')
    try {
      const r = await fn()
      if (mensagem) setOk(mensagem)
      carregar()
      return r
    } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }

  const abrirDetalhe = async (linha: any) => {
    setDetalhe(linha)
    api(`/fiscal/nfe/${linha.id}/eventos`).then(setEventos).catch(() => setEventos([]))
  }

  const transmitir = (l: any) => executar(async () => {
    const r = await api(`/fiscal/nfe/${l.id}/transmitir`, { method: 'POST' })
    if (r.status_nfe === 'AUTORIZADA') setOk(`NF-e ${l.numero} autorizada · protocolo ${r.protocolo}`)
    else setErro(`NF-e ${l.numero} ${r.status_nfe}: ${r.cstat} - ${r.motivo}`)
    return r
  })

  const cancelar = async (l: any) => {
    const justificativa = await pedirTexto('Justificativa do cancelamento (mínimo 15 caracteres, exigência da SEFAZ):')
    if (!justificativa) return
    executar(() => api(`/fiscal/nfe/${l.id}/cancelar`, { body: { justificativa } }),
      `NF-e ${l.numero} cancelada na SEFAZ e revertida no ERP`)
  }

  const corrigir = async (l: any) => {
    const texto = await pedirTexto('Texto da carta de correção (15 a 1000 caracteres):')
    if (!texto) return
    executar(() => api(`/fiscal/nfe/${l.id}/carta-correcao`, { body: { texto } }),
      `Carta de correção registrada para a NF-e ${l.numero}`)
  }

  const consultar = (l: any) => executar(async () => {
    const r = await api(`/fiscal/nfe/${l.id}/consultar`, { method: 'POST' })
    setOk(`Situação na SEFAZ: ${r.cstat} - ${r.motivo}`)
    return r
  })

  return (
    <>
      <div className="topo">
        <h1>Monitor de NF-e</h1>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {servico && (
            <span className={`status ${servico.em_operacao ? 'AUTORIZADA' : 'REJEITADA'}`}>
              SEFAZ {servico.uf} · {servico.em_operacao ? 'em operação' : `indisponível (${servico.cstat})`}
              {' · '}{servico.ambiente === 1 ? 'produção' : 'homologação'} · {servico.modo}
            </span>
          )}
          <button onClick={() => api('/fiscal/nfe/status-servico').then(setServico).catch(e => setErro(e.message))}>
            Verificar serviço
          </button>
        </div>
      </div>

      <div className="filtros">
        <label>Chave de acesso<input placeholder="44 dígitos" value={filtro.q}
          onChange={e => setFiltro({ ...filtro, q: e.target.value })} style={{ width: 330 }} /></label>
        <label>Situação
          <select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}>
            <option value="">Todas</option>{SITUACOES.map(s => <option key={s}>{s}</option>)}
          </select>
        </label>
      </div>

      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}

      <div className="tabela">
        <table>
          <thead><tr><th>Nº</th><th>Série</th><th>Emissão</th><th>Destinatário</th><th className="num">Valor</th>
            <th>Situação SEFAZ</th><th>cStat</th><th>Protocolo</th><th /></tr></thead>
          <tbody>
            {linhas.map(l => (
              <tr key={l.id}>
                <td>{l.numero}</td><td>{l.serie}</td><td>{dataBR(l.emissao)}</td><td>{l.parceiro}</td>
                <td className="num">{brl(l.valor_total)}</td>
                <td><span className={`status ${l.status_nfe}`}>{rotuloCodigo(l.status_nfe)}</span></td>
                <td title={l.motivo ?? ''}>{l.cstat ?? ''}</td>
                <td>{l.protocolo ?? ''}</td>
                <td className="acoes">
                  {podeTransmitir && (l.status_nfe === 'GERADA' || l.status_nfe === 'REJEITADA' || l.status_nfe === 'INDETERMINADA') && (
                    <button className="pequeno primario" disabled={ocupado} onClick={() => transmitir(l)}>Transmitir</button>
                  )}
                  {l.status_nfe === 'AUTORIZADA' && podeTransmitir && (
                    <button className="pequeno" disabled={ocupado} onClick={() => corrigir(l)}>CC-e</button>
                  )}
                  {l.status_nfe === 'AUTORIZADA' && podeCancelar && (
                    <button className="pequeno perigo" disabled={ocupado} onClick={() => cancelar(l)}>Cancelar</button>
                  )}
                  <button className="pequeno" onClick={() => abrirDetalhe(l)}>Detalhes</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {linhas.length === 0 && <div className="vazio">Nenhuma NF-e emitida.</div>}
      </div>

      {detalhe && (
        <Modal titulo={`NF-e ${detalhe.numero} — série ${detalhe.serie}`} onFechar={() => setDetalhe(null)}>
          <p className="muted">
            {detalhe.parceiro} · {brl(detalhe.valor_total)} · emissão {dataBR(detalhe.emissao)}<br />
            <span className={`status ${detalhe.status_nfe}`}>{rotuloCodigo(detalhe.status_nfe)}</span>
            {detalhe.cstat && <> · cStat {detalhe.cstat} — {detalhe.motivo}</>}
            {detalhe.protocolo && <><br />Protocolo {detalhe.protocolo} · autorizada em {dataBR(detalhe.autorizada_em)}</>}
          </p>
          <div className="campo"><span>Chave de acesso</span><code>{detalhe.chave}</code></div>

          <h2 style={{ marginTop: 16 }}>Eventos registrados</h2>
          <div className="tabela"><table>
            <thead><tr><th>Evento</th><th>Seq.</th><th>cStat</th><th>Protocolo</th><th>Justificativa / correção</th></tr></thead>
            <tbody>{eventos.map(e => (
              <tr key={e.id}><td>{e.descricao}</td><td>{e.sequencia}</td><td>{e.cstat}</td>
                <td>{e.protocolo}</td><td>{e.justificativa}</td></tr>
            ))}</tbody>
          </table>{eventos.length === 0 && <div className="vazio">Nenhum evento.</div>}</div>

          <div className="botoes">
            <button onClick={() => baixar(`/fiscal/nfe/${detalhe.id}/danfe`)}>DANFE (PDF)</button>
            <button onClick={() => baixar(`/fiscal/nfe/${detalhe.id}/xml`)}>XML</button>
            <button onClick={() => consultar(detalhe)}>Consultar na SEFAZ</button>
            <button onClick={() => setDetalhe(null)}>Fechar</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Inutilização de numeração ----------------------------------------------

export function Inutilizacoes() {
  const { pode } = useAuth()
  const [linhas, setLinhas] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [form, setForm] = useState<any | null>(null)

  const carregar = useCallback(() => {
    api('/fiscal/nfe/inutilizacoes').then(setLinhas).catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar() }, [carregar])

  const enviar = (f: any) => {
    setErro(''); setOk('')
    api('/fiscal/nfe/inutilizar', { body: {
      serie: Number(f.serie), numero_inicial: Number(f.numero_inicial), numero_final: Number(f.numero_final),
      justificativa: f.justificativa, ano: f.ano ? Number(f.ano) : null, modelo: f.modelo,
    } }).then(r => {
      setOk(`Faixa ${r.numero_inicial}-${r.numero_final} inutilizada · protocolo ${r.protocolo}`)
      setForm(null); carregar()
    }).catch(e => setErro(e.message))
  }

  return (
    <>
      <div className="topo">
        <h1>Inutilização de numeração de NF-e</h1>
        {pode('FIS_NFE', 'inutilizar') && (
          <button className="primario" onClick={() => { setErro(''); setForm({ serie: 1, numero_inicial: '', numero_final: '', justificativa: '', ano: '', modelo: '55' }) }}>
            Inutilizar faixa
          </button>
        )}
      </div>
      <p className="muted">Use quando houver quebra de sequência na numeração (número pulado que nunca foi
        autorizado). A SEFAZ exige justificativa de 15 a 255 caracteres.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <div className="tabela">
        <table>
          <thead><tr><th>Ano</th><th>Modelo</th><th>Série</th><th>Faixa</th><th>cStat</th><th>Protocolo</th><th>Justificativa</th></tr></thead>
          <tbody>
            {linhas.map(l => (
              <tr key={l.id}><td>{l.ano}</td><td>{l.modelo}</td><td>{l.serie}</td>
                <td>{l.numero_inicial} a {l.numero_final}</td><td>{l.cstat}</td><td>{l.protocolo}</td>
                <td>{l.justificativa}</td></tr>
            ))}
          </tbody>
        </table>
        {linhas.length === 0 && <div className="vazio">Nenhuma faixa inutilizada.</div>}
      </div>

      {form && (
        <Modal estreito titulo="Inutilizar faixa de numeração" onFechar={() => setForm(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={e => { e.preventDefault(); enviar(form) }}>
            <div className="form">
              <label className="span1">Modelo
                <select value={form.modelo} onChange={e => setForm({ ...form, modelo: e.target.value })}>
                  <option value="55">55 - NF-e</option><option value="65">65 - NFC-e</option>
                </select>
              </label>
              <label className="span1">Série *<input type="number" min="0" required value={form.serie}
                onChange={e => setForm({ ...form, serie: e.target.value })} /></label>
              <label className="span1">Nº inicial *<input type="number" min="1" required value={form.numero_inicial}
                onChange={e => setForm({ ...form, numero_inicial: e.target.value })} /></label>
              <label className="span1">Nº final *<input type="number" min="1" required value={form.numero_final}
                onChange={e => setForm({ ...form, numero_final: e.target.value })} /></label>
              <label className="span2">Ano (vazio = atual)<input type="number" value={form.ano}
                onChange={e => setForm({ ...form, ano: e.target.value })} /></label>
              <label className="span4">Justificativa * (15 a 255 caracteres)
                <textarea rows={2} required minLength={15} maxLength={255} value={form.justificativa}
                  onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setForm(null)}>Cancelar</button>
              <button type="submit" className="primario">Transmitir inutilização</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
