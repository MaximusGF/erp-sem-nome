import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import TituloFicha from '../components/TituloFicha'

type Props = { tipo: 'RECEBER' | 'PAGAR' }

export default function Titulos({ tipo }: Props) {
  const receber = tipo === 'RECEBER'
  const [linhas, setLinhas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ status: 'PENDENTE', q: '', de: '', ate: '' })
  const [parceiros, setParceiros] = useState<any[]>([])
  const [contas, setContas] = useState<any[]>([])
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [baixando, setBaixando] = useState<any | null>(null)
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const [datas, setDatas] = useState<any | null>(null)
  const [ficha, setFicha] = useState<number | null>(null)
  const [marcados, setMarcados] = useState<number[]>([])

  const carregar = useCallback(() => {
    const qs = new URLSearchParams({ tipo })
    if (filtro.status) qs.set('status', filtro.status)
    if (filtro.q) qs.set('q', filtro.q)
    if (filtro.de) qs.set('vencimento_de', filtro.de)
    if (filtro.ate) qs.set('vencimento_ate', filtro.ate)
    api(`/financeiro/titulos?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [tipo, filtro])

  useEffect(() => { carregar() }, [carregar])
  useEffect(() => {
    api(`/cadastros/parceiros?ativo=true&${receber ? 'eh_cliente' : 'eh_fornecedor'}=true`).then(setParceiros)
    api('/financeiro/contas').then(cs => setContas(cs.filter((c: any) => c.ativa)))
    api('/cadastros/naturezas?ativo=true').then(ns => setNaturezas(ns.filter((n: any) => n.tipo === (receber ? 'RECEITA' : 'DESPESA'))))
  }, [receber])

  const executar = async (fn: () => Promise<unknown>, depois?: () => void) => {
    try {
      setErro('')
      await fn()
      depois?.()
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const abrirDetalhe = (id: number) => api(`/financeiro/titulos/${id}`).then(setDetalhe).catch(e => setErro(e.message))

  const total = linhas.reduce((s, t) => s + t.saldo, 0)
  const hj = hoje()

  return (
    <>
      <div className="topo">
        <h1>Contas a {receber ? 'receber' : 'pagar'}</h1>
        <button className="primario" onClick={() => { setErro(''); setNovo({ tipo, prefixo: '', numero: '', parcela: 1, emissao: hj, vencimento: hj, valor: '' }) }}>
          Novo título
        </button>
      </div>
      <div className="filtros">
        <label>Busca<input placeholder="Número, histórico, parceiro…" value={filtro.q} onChange={e => setFiltro({ ...filtro, q: e.target.value })} /></label>
        <label>Status
          <select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}>
            <option value="PENDENTE">Pendentes</option><option value="">Todos</option>
            <option>ABERTO</option><option>PARCIAL</option><option>BAIXADO</option><option>CANCELADO</option><option value="APROVACAO">Aguardando aprovação</option>
          </select>
        </label>
        <label>Vencimento de<input type="date" value={filtro.de} onChange={e => setFiltro({ ...filtro, de: e.target.value })} /></label>
        <label>até<input type="date" value={filtro.ate} onChange={e => setFiltro({ ...filtro, ate: e.target.value })} /></label>
      </div>
      {erro && !baixando && !novo && <div className="erro">{erro}</div>}
      <div className="tabela">
        <table>
          <thead>
            <tr><th></th><th>Título</th><th>{receber ? 'Cliente' : 'Fornecedor'}</th><th>Emissão</th><th>Vencimento</th><th>Previsão de baixa</th><th>Status</th><th>Origem</th><th className="num">Valor</th><th className="num">Saldo</th><th /></tr>
          </thead>
          <tbody>
            {linhas.map(t => {
              const pendente = t.status === 'ABERTO' || t.status === 'PARCIAL'
              return (
                <tr key={t.id}>
                  <td>{pendente && <input type="checkbox" checked={marcados.includes(t.id)} onChange={e => setMarcados(e.target.checked ? [...marcados, t.id] : marcados.filter(x => x !== t.id))} />}</td>
                  <td>{t.prefixo}{t.numero}/{t.parcela}</td>
                  <td>{t.parceiro_nome}</td>
                  <td>{dataBR(t.emissao)}</td>
                  <td className={pendente && t.vencimento < hj ? 'vencido' : ''}>{dataBR(t.vencimento)}</td>
                  <td title={t.data_previsao_baixa !== t.vencimento ? 'Previsão diferente do vencimento' : undefined}>
                    {dataBR(t.data_previsao_baixa)}{t.data_previsao_baixa !== t.vencimento ? ' *' : ''}</td>
                  <td><span className={`status ${t.status}`}>{t.status}</span></td>
                  <td>{t.origem}</td>
                  <td className="num">{brl(t.valor)}</td>
                  <td className="num">{brl(t.saldo)}</td>
                  <td className="acoes">
                    {pendente && <button className="pequeno primario" onClick={() => {
                      setErro('')
                      setBaixando({ titulo: t, conta_bancaria_id: contas[0]?.id ?? '', data: hj, valor: t.saldo, juros: 0, multa: 0, desconto: 0, historico: '' })
                    }}>{receber ? 'Receber' : 'Pagar'}</button>}
                    {pendente && <button className="pequeno" onClick={() => {
                      setErro('')
                      setDatas({ titulo: t, vencimento: t.vencimento, previsao: t.data_previsao_baixa, motivo: '' })
                    }}>Datas</button>}
                    <button className="pequeno" onClick={() => setFicha(t.id)}>Ficha</button>
                    <button className="pequeno" onClick={() => abrirDetalhe(t.id)}>Baixas</button>
                    {t.origem === 'MANUAL' && ['ABERTO', 'APROVACAO'].includes(t.status) && (
                      <button className="pequeno perigo" onClick={() => { const motivo = prompt('Motivo do cancelamento:'); if (motivo) executar(() => api(`/financeiro/titulos/${t.id}/cancelar`, { body: { motivo, data: hj } })) }}>Cancelar</button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
          {linhas.length > 0 && (
            <tfoot><tr><td colSpan={9}><strong>Saldo total ({linhas.length} títulos)</strong></td><td className="num"><strong>{brl(total)}</strong></td><td /></tr></tfoot>
          )}
        </table>
        {linhas.length === 0 && <div className="vazio">Nenhum título encontrado.</div>}
      </div>

      {marcados.length >= 2 && <div className="botoes">
        <button className="primario" onClick={() => {
          const numero = prompt('Número do título agrupado:'); if (!numero) return
          const venc = prompt('Vencimento (AAAA-MM-DD):', hj); if (!venc) return
          executar(() => api('/financeiro/titulos/agrupar', { body: { titulos: marcados, numero, vencimento: venc } }), () => setMarcados([]))
        }}>Agrupar {marcados.length} títulos</button></div>}
      {ficha && <TituloFicha id={ficha} onFechar={() => setFicha(null)} onMudou={carregar} />}

      {baixando && (
        <Modal estreito titulo={`${receber ? 'Recebimento' : 'Pagamento'} — ${baixando.titulo.prefixo}${baixando.titulo.numero}/${baixando.titulo.parcela}`} onFechar={() => setBaixando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <p>{baixando.titulo.parceiro_nome} · saldo {brl(baixando.titulo.saldo)}</p>
          <form onSubmit={e => {
            e.preventDefault()
            const { titulo, ...b } = baixando
            executar(() => api(`/financeiro/titulos/${titulo.id}/baixas`, {
              body: { ...b, conta_bancaria_id: Number(b.conta_bancaria_id), valor: Number(b.valor), juros: Number(b.juros || 0),
                multa: Number(b.multa || 0), desconto: Number(b.desconto || 0), historico: b.historico || null },
            }), () => setBaixando(null))
          }}>
            <div className="form">
              <label className="span4">Conta bancária *
                <select required value={baixando.conta_bancaria_id} onChange={e => setBaixando({ ...baixando, conta_bancaria_id: e.target.value })}>
                  <option value="" />{contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}
                </select>
              </label>
              <label className="span2">Data<input type="date" required value={baixando.data} onChange={e => setBaixando({ ...baixando, data: e.target.value })} /></label>
              <label className="span2">Valor principal *<input type="number" step="0.01" min="0.01" required value={baixando.valor} onChange={e => setBaixando({ ...baixando, valor: e.target.value })} /></label>
              <label className="span1">Juros<input type="number" step="0.01" min="0" value={baixando.juros} onChange={e => setBaixando({ ...baixando, juros: e.target.value })} /></label>
              <label className="span1">Multa<input type="number" step="0.01" min="0" value={baixando.multa} onChange={e => setBaixando({ ...baixando, multa: e.target.value })} /></label>
              <label className="span2">Desconto<input type="number" step="0.01" min="0" value={baixando.desconto} onChange={e => setBaixando({ ...baixando, desconto: e.target.value })} /></label>
              <label className="span4">Histórico<input value={baixando.historico} onChange={e => setBaixando({ ...baixando, historico: e.target.value })} /></label>
            </div>
            <p><strong>Valor movimentado: {brl(Number(baixando.valor || 0) + Number(baixando.juros || 0) + Number(baixando.multa || 0) - Number(baixando.desconto || 0))}</strong></p>
            <div className="botoes">
              <button type="button" onClick={() => setBaixando(null)}>Cancelar</button>
              <button type="submit" className="primario">Confirmar</button>
            </div>
          </form>
        </Modal>
      )}

      {detalhe && (
        <Modal titulo={`Título ${detalhe.prefixo}${detalhe.numero}/${detalhe.parcela}`} onFechar={() => setDetalhe(null)}>
          <p>{detalhe.parceiro_nome} · {detalhe.historico}<br />
            Valor {brl(detalhe.valor)} · Saldo {brl(detalhe.saldo)} · <span className={`status ${detalhe.status}`}>{detalhe.status}</span></p>
          <div className="tabela">
            <table>
              <thead><tr><th>Data</th><th className="num">Principal</th><th className="num">Juros</th><th className="num">Multa</th><th className="num">Desconto</th><th className="num">Movimento</th><th /></tr></thead>
              <tbody>
                {detalhe.baixas.map((b: any) => (
                  <tr key={b.id} style={b.estornada ? { textDecoration: 'line-through', opacity: .6 } : undefined}>
                    <td>{dataBR(b.data)}</td>
                    <td className="num">{brl(b.valor)}</td><td className="num">{brl(b.juros)}</td>
                    <td className="num">{brl(b.multa)}</td><td className="num">{brl(b.desconto)}</td>
                    <td className="num">{brl(b.valor_movimento)}</td>
                    <td className="acoes">
                      {!b.estornada && detalhe.status !== 'CANCELADO' && (
                        <button className="pequeno perigo" onClick={() => {
                          const data = prompt('Data do estorno (AAAA-MM-DD) — pode ser diferente da baixa:', hoje())
                          if (!data) return
                          const motivo = prompt('Motivo do estorno:')
                          if (!motivo) return
                          executar(() => api(`/financeiro/baixas/${b.id}/estornar`, { body: { data, motivo } }),
                            () => abrirDetalhe(detalhe.id))
                        }}>Estornar</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {detalhe.baixas.length === 0 && <div className="vazio">Nenhuma baixa.</div>}
          </div>
          {erro && <div className="erro" style={{ marginTop: 12 }}>{erro}</div>}
          <div className="botoes"><button onClick={() => setDetalhe(null)}>Fechar</button></div>
        </Modal>
      )}

      {datas && (
        <Modal estreito titulo={`Datas — ${datas.titulo.prefixo}${datas.titulo.numero}/${datas.titulo.parcela}`} onFechar={() => setDatas(null)}>
          {erro && <div className="erro">{erro}</div>}
          <p>{datas.titulo.parceiro_nome} · saldo {brl(datas.titulo.saldo)}</p>
          <form onSubmit={e => {
            e.preventDefault()
            const qs = new URLSearchParams()
            if (datas.vencimento !== datas.titulo.vencimento) qs.set('vencimento', datas.vencimento)
            if (datas.previsao !== datas.titulo.data_previsao_baixa) qs.set('previsao_baixa', datas.previsao)
            if (datas.motivo) qs.set('motivo', datas.motivo)
            executar(() => api(`/financeiro/titulos/${datas.titulo.id}/datas?${qs}`, { method: 'PATCH' }), () => setDatas(null))
          }}>
            <div className="form">
              <label className="span2">Vencimento<input type="date" required value={datas.vencimento}
                onChange={e => setDatas({ ...datas, vencimento: e.target.value,
                  // previsão ainda igual ao vencimento acompanha a prorrogação; se já foi ajustada, fica como está
                  ...(datas.previsao === datas.vencimento ? { previsao: e.target.value } : {}) })} /></label>
              <label className="span2">Previsão de baixa<input type="date" required value={datas.previsao}
                onChange={e => setDatas({ ...datas, previsao: e.target.value })} /></label>
              <label className="span4">Motivo<input maxLength={250} value={datas.motivo} placeholder="Ex.: cliente pediu prorrogação"
                onChange={e => setDatas({ ...datas, motivo: e.target.value })} /></label>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setDatas(null)}>Cancelar</button>
              <button type="submit" className="primario">Salvar datas</button>
            </div>
          </form>
        </Modal>
      )}

      {novo && (
        <Modal titulo={`Novo título a ${receber ? 'receber' : 'pagar'}`} onFechar={() => setNovo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={e => {
            e.preventDefault()
            const { previsao_manual: _, ...dadosNovo } = novo
            executar(() => api('/financeiro/titulos', {
              body: { ...dadosNovo, data_previsao_baixa: novo.data_previsao_baixa || novo.vencimento,
                parceiro_id: Number(novo.parceiro_id), parcela: Number(novo.parcela), valor: Number(novo.valor),
                natureza_id: novo.natureza_id ? Number(novo.natureza_id) : null, historico: novo.historico || null },
            }), () => setNovo(null))
          }}>
            <div className="form">
              <label className="span4">{receber ? 'Cliente' : 'Fornecedor'} *
                <select required value={novo.parceiro_id ?? ''} onChange={e => setNovo({ ...novo, parceiro_id: e.target.value })}>
                  <option value="" />{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}
                </select>
              </label>
              <label className="span1">Prefixo<input maxLength={5} value={novo.prefixo} onChange={e => setNovo({ ...novo, prefixo: e.target.value })} /></label>
              <label className="span2">Número *<input required value={novo.numero} onChange={e => setNovo({ ...novo, numero: e.target.value })} /></label>
              <label className="span1">Parcela<input type="number" min="1" value={novo.parcela} onChange={e => setNovo({ ...novo, parcela: e.target.value })} /></label>
              <label className="span1">Emissão<input type="date" required value={novo.emissao} onChange={e => setNovo({ ...novo, emissao: e.target.value })} /></label>
              <label className="span1">Vencimento<input type="date" required value={novo.vencimento} onChange={e => setNovo({
                ...novo, vencimento: e.target.value,
                // enquanto ninguém mexeu na previsão, ela acompanha o vencimento
                ...(novo.previsao_manual ? {} : { data_previsao_baixa: e.target.value }),
              })} /></label>
              <label className="span1">Previsão de baixa<input type="date" required value={novo.data_previsao_baixa ?? novo.vencimento}
                onChange={e => setNovo({ ...novo, data_previsao_baixa: e.target.value, previsao_manual: true })} /></label>
              <label className="span2">Valor *<input type="number" step="0.01" min="0.01" required value={novo.valor} onChange={e => setNovo({ ...novo, valor: e.target.value })} /></label>
              <label className="span2">Natureza
                <select value={novo.natureza_id ?? ''} onChange={e => setNovo({ ...novo, natureza_id: e.target.value })}>
                  <option value="" />{naturezas.map(n => <option key={n.id} value={n.id}>{n.codigo} - {n.descricao}</option>)}
                </select>
              </label>
              <label className="span2">Histórico<input value={novo.historico ?? ''} onChange={e => setNovo({ ...novo, historico: e.target.value })} /></label>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setNovo(null)}>Cancelar</button>
              <button type="submit" className="primario">Salvar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
