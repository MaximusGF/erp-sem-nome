import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import TituloFicha from '../components/TituloFicha'
import { pedirTexto } from '../components/Dialogo'
import { Carregando } from '../components/Casca'
import { rotuloCodigo } from '../rotulos'

type Props = { tipo: 'RECEBER' | 'PAGAR' }

// Nome legível do status (o filtro e a classe CSS continuam usando o código).
const rotuloStatus = (s: string, receber: boolean) => ({
  ABERTO: 'Em aberto', PARCIAL: receber ? 'Recebido em parte' : 'Pago em parte', BAIXADO: receber ? 'Recebido' : 'Pago',
  CANCELADO: 'Cancelado', APROVACAO: 'Aguardando aprovação',
} as Record<string, string>)[s] ?? s

export default function Titulos({ tipo }: Props) {
  const receber = tipo === 'RECEBER'
  const [linhas, setLinhas] = useState<any[] | null>(null)
  const [filtro, setFiltro] = useState({ status: 'PENDENTE', q: '', de: '', ate: '' })
  const [termo, setTermo] = useState('')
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
  const [agrupando, setAgrupando] = useState<{ numero: string; vencimento: string } | null>(null)
  const [estornando, setEstornando] = useState<{ baixa: number; data: string; motivo: string } | null>(null)

  const carregar = useCallback(() => {
    const qs = new URLSearchParams({ tipo })
    if (filtro.status) qs.set('status', filtro.status)
    if (filtro.q) qs.set('q', filtro.q)
    if (filtro.de) qs.set('vencimento_de', filtro.de)
    if (filtro.ate) qs.set('vencimento_ate', filtro.ate)
    api(`/financeiro/titulos?${qs}`).then(setLinhas).catch(e => setErro(e.message))
  }, [tipo, filtro])

  useEffect(() => { carregar() }, [carregar])
  // a busca espera a pessoa parar de digitar antes de consultar
  useEffect(() => {
    const t = setTimeout(() => setFiltro(f => (f.q === termo ? f : { ...f, q: termo })), 300)
    return () => clearTimeout(t)
  }, [termo])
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

  const lista = linhas ?? []
  const total = lista.reduce((s, t) => s + t.saldo, 0)
  const hj = hoje()
  const pendente = (t: any) => t.status === 'ABERTO' || t.status === 'PARCIAL'
  const vencidos = lista.filter(t => pendente(t) && t.vencimento < hj).length
  const saldoMarcado = lista.filter(t => marcados.includes(t.id)).reduce((s, t) => s + t.saldo, 0)

  // atalhos de vencimento: só preenchem os filtros que já existem (status pendente + intervalo de vencimento)
  const ATALHOS: [string, { status: string; de: string; ate: string }][] = [
    ['Todos pendentes', { status: 'PENDENTE', de: '', ate: '' }],
    ['Vencidos', { status: 'PENDENTE', de: '', ate: hoje(-1) }],
    ['Vencem hoje', { status: 'PENDENTE', de: hj, ate: hj }],
    ['Próximos 7 dias', { status: 'PENDENTE', de: hj, ate: hoje(7) }],
  ]
  const atalhoAtivo = (a: { status: string; de: string; ate: string }) => filtro.status === a.status && filtro.de === a.de && filtro.ate === a.ate

  return (
    <>
      <div className="topo">
        <div>
          <h1>Contas a {receber ? 'receber' : 'pagar'}</h1>
          <p className="muted" style={{ margin: '4px 0 0' }}>
            Clique em um título para abrir a ficha completa (aprovação, cobrança, anexos e histórico).
          </p>
        </div>
        <button className="primario" onClick={() => { setErro(''); setNovo({ tipo, prefixo: '', numero: '', parcela: 1, emissao: hj, vencimento: hj, valor: '' }) }}>
          Novo título
        </button>
      </div>
      <div className="chips" role="group" aria-label="Atalhos de vencimento" style={{ marginBottom: 12 }}>
        {ATALHOS.map(([nome, a]) => (
          <button key={nome} className={`chip${atalhoAtivo(a) ? ' on' : ''}`} aria-pressed={atalhoAtivo(a)}
            onClick={() => setFiltro(f => ({ ...f, ...a }))}>{nome}</button>
        ))}
      </div>
      <div className="filtros">
        <label>Busca<input type="search" placeholder="Número, histórico, parceiro…" value={termo} onChange={e => setTermo(e.target.value)} /></label>
        <label>Status
          <select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}>
            <option value="PENDENTE">Pendentes</option><option value="">Todos</option>
            {['ABERTO', 'PARCIAL', 'BAIXADO', 'CANCELADO'].map(s => <option key={s} value={s}>{rotuloStatus(s, receber)}</option>)}
            <option value="APROVACAO">Aguardando aprovação</option>
          </select>
        </label>
        <label>Vencimento de<input type="date" value={filtro.de} onChange={e => setFiltro({ ...filtro, de: e.target.value })} /></label>
        <label>até<input type="date" value={filtro.ate} onChange={e => setFiltro({ ...filtro, ate: e.target.value })} /></label>
      </div>
      {erro && !baixando && !novo && !agrupando && !estornando && !datas && <div className="erro">{erro}</div>}
      {linhas === null ? <Carregando /> : (
        <>
          <p className="muted" style={{ margin: '0 0 8px' }}>
            {lista.length} {lista.length === 1 ? 'título' : 'títulos'} · saldo {brl(total)}
            {vencidos > 0 && <> · <span className="vencido">{vencidos} {vencidos === 1 ? 'vencido' : 'vencidos'}</span></>}
          </p>
          <div className="tabela">
            <table>
              <thead>
                <tr><th><span className="sr-only">Selecionar</span></th><th>Título</th><th>{receber ? 'Cliente' : 'Fornecedor'}</th><th>Emissão</th><th>Vencimento</th><th>Previsão de baixa</th><th>Status</th><th>Origem</th><th className="num">Valor</th><th className="num">Saldo</th><th><span className="sr-only">Ações</span></th></tr>
              </thead>
              <tbody>
                {lista.map(t => {
                  const ehPendente = pendente(t)
                  const doc = `${t.prefixo}${t.numero}/${t.parcela}`
                  return (
                    <tr key={t.id} className={`clicavel${marcados.includes(t.id) ? ' selecionada' : ''}`} onClick={() => setFicha(t.id)}>
                      <td onClick={e => e.stopPropagation()}>{ehPendente && (
                        <input type="checkbox" aria-label={`Selecionar título ${doc}`} checked={marcados.includes(t.id)}
                          onChange={e => setMarcados(e.target.checked ? [...marcados, t.id] : marcados.filter(x => x !== t.id))} />
                      )}</td>
                      <td>{doc}</td>
                      <td>{t.parceiro_nome}</td>
                      <td>{dataBR(t.emissao)}</td>
                      <td className={ehPendente && t.vencimento < hj ? 'vencido' : ''}>{dataBR(t.vencimento)}</td>
                      <td title={t.data_previsao_baixa !== t.vencimento ? 'Previsão diferente do vencimento' : undefined}>
                        {dataBR(t.data_previsao_baixa)}{t.data_previsao_baixa !== t.vencimento ? ' *' : ''}</td>
                      <td><span className={`status ${t.status}`}>{rotuloStatus(t.status, receber)}</span></td>
                      <td>{rotuloCodigo(t.origem)}</td>
                      <td className="num">{brl(t.valor)}</td>
                      <td className="num">{brl(t.saldo)}</td>
                      <td className="acoes" onClick={e => e.stopPropagation()}>
                        {ehPendente && <button className="pequeno primario" onClick={() => {
                          setErro('')
                          setBaixando({ titulo: t, conta_bancaria_id: contas[0]?.id ?? '', data: hj, valor: t.saldo, juros: 0, multa: 0, desconto: 0, historico: '' })
                        }}>{receber ? 'Receber' : 'Pagar'}</button>}
                        {ehPendente && <button className="pequeno" onClick={() => {
                          setErro('')
                          setDatas({ titulo: t, vencimento: t.vencimento, previsao: t.data_previsao_baixa, motivo: '' })
                        }}>Datas</button>}
                        {/* a ficha abre clicando na linha (ou Enter nela, pelo teclado) */}
                        <button className="pequeno" onClick={() => abrirDetalhe(t.id)}>Baixas</button>
                        {t.origem === 'MANUAL' && ['ABERTO', 'APROVACAO'].includes(t.status) && (
                          <button className="pequeno perigo" onClick={async () => { const motivo = await pedirTexto('Motivo do cancelamento:'); if (motivo) executar(() => api(`/financeiro/titulos/${t.id}/cancelar`, { body: { motivo, data: hj } })) }}>Cancelar</button>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
              {lista.length > 0 && (
                <tfoot><tr><td colSpan={9}><strong>Saldo total ({lista.length} títulos)</strong></td><td className="num"><strong>{brl(total)}</strong></td><td /></tr></tfoot>
              )}
            </table>
            {lista.length === 0 && <div className="vazio">Nenhum título encontrado. Troque o atalho de vencimento ou os filtros acima.</div>}
          </div>
        </>
      )}

      {marcados.length > 0 && (
        <div className="botoes barra-salvar">
          <div className="esquerda">
            <span>{marcados.length} {marcados.length === 1 ? 'título selecionado' : 'títulos selecionados'} · saldo {brl(saldoMarcado)}</span>
            <button className="pequeno" onClick={() => setMarcados([])}>Limpar seleção</button>
          </div>
          {marcados.length >= 2
            ? <button className="primario" onClick={() => { setErro(''); setAgrupando({ numero: '', vencimento: hj }) }}>Agrupar {marcados.length} títulos</button>
            : <span className="muted">Selecione mais um título para agrupar</span>}
        </div>
      )}
      {ficha && <TituloFicha id={ficha} onFechar={() => setFicha(null)} onMudou={carregar} />}

      {agrupando && (
        <Modal estreito titulo={`Agrupar ${marcados.length} títulos`} onFechar={() => setAgrupando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <p className="muted">Os títulos selecionados são substituídos por um único título com o saldo somado ({brl(saldoMarcado)}).</p>
          <form onSubmit={e => {
            e.preventDefault()
            executar(() => api('/financeiro/titulos/agrupar', { body: { titulos: marcados, numero: agrupando.numero, vencimento: agrupando.vencimento } }),
              () => { setMarcados([]); setAgrupando(null) })
          }}>
            <div className="form">
              <label className="span2">Número do título agrupado *
                <input required autoFocus value={agrupando.numero} onChange={e => setAgrupando({ ...agrupando, numero: e.target.value })} /></label>
              <label className="span2">Vencimento *
                <input type="date" required value={agrupando.vencimento} onChange={e => setAgrupando({ ...agrupando, vencimento: e.target.value })} /></label>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setAgrupando(null)}>Cancelar</button>
              <button type="submit" className="primario">Agrupar</button>
            </div>
          </form>
        </Modal>
      )}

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
            </div>
            <details className="secao" open={[baixando.juros, baixando.multa, baixando.desconto].some(v => Number(v || 0) > 0) || undefined}>
              <summary>Juros, multa e desconto</summary>
              <div className="form">
                <label className="span1">Juros<input type="number" step="0.01" min="0" value={baixando.juros} onChange={e => setBaixando({ ...baixando, juros: e.target.value })} /></label>
                <label className="span1">Multa<input type="number" step="0.01" min="0" value={baixando.multa} onChange={e => setBaixando({ ...baixando, multa: e.target.value })} /></label>
                <label className="span2">Desconto<input type="number" step="0.01" min="0" value={baixando.desconto} onChange={e => setBaixando({ ...baixando, desconto: e.target.value })} /></label>
              </div>
            </details>
            <div className="form" style={{ marginTop: 12 }}>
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
          <div className="resumo-documento">
            <div><span className="rotulo">{receber ? 'Cliente' : 'Fornecedor'}</span>{detalhe.parceiro_nome}</div>
            <div><span className="rotulo">Valor</span>{brl(detalhe.valor)}</div>
            <div><span className="rotulo">Saldo</span><strong>{brl(detalhe.saldo)}</strong></div>
            <div><span className="rotulo">Status</span><span className={`status ${detalhe.status}`}>{rotuloStatus(detalhe.status, receber)}</span></div>
            {detalhe.historico && <div><span className="rotulo">Histórico</span>{detalhe.historico}</div>}
          </div>
          <div className="tabela">
            <table>
              <thead><tr><th>Data</th><th className="num">Principal</th><th className="num">Juros</th><th className="num">Multa</th><th className="num">Desconto</th><th className="num">Movimento</th><th><span className="sr-only">Ações</span></th></tr></thead>
              <tbody>
                {detalhe.baixas.map((b: any) => (
                  <tr key={b.id} style={b.estornada ? { textDecoration: 'line-through', opacity: .6 } : undefined}>
                    <td>{dataBR(b.data)}{b.estornada && <span className="sr-only"> (estornada)</span>}</td>
                    <td className="num">{brl(b.valor)}</td><td className="num">{brl(b.juros)}</td>
                    <td className="num">{brl(b.multa)}</td><td className="num">{brl(b.desconto)}</td>
                    <td className="num">{brl(b.valor_movimento)}</td>
                    <td className="acoes">
                      {!b.estornada && detalhe.status !== 'CANCELADO' && (
                        <button className="pequeno perigo" onClick={() => { setErro(''); setEstornando({ baixa: b.id, data: hoje(), motivo: '' }) }}>Estornar</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {detalhe.baixas.length === 0 && <div className="vazio">Nenhuma baixa.</div>}
          </div>
          {erro && !estornando && <div className="erro" style={{ marginTop: 12 }}>{erro}</div>}
          <div className="botoes"><button onClick={() => setDetalhe(null)}>Fechar</button></div>
        </Modal>
      )}

      {estornando && detalhe && (
        <Modal estreito titulo="Estornar baixa" onFechar={() => setEstornando(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={e => {
            e.preventDefault()
            executar(() => api(`/financeiro/baixas/${estornando.baixa}/estornar`, { body: { data: estornando.data, motivo: estornando.motivo } }),
              () => { setEstornando(null); abrirDetalhe(detalhe.id) })
          }}>
            <div className="form">
              <label className="span4">Data do estorno *
                <input type="date" required value={estornando.data} onChange={e => setEstornando({ ...estornando, data: e.target.value })} />
                <small>Pode ser diferente da data da baixa.</small></label>
              <label className="span4">Motivo do estorno *
                <input required autoFocus value={estornando.motivo} onChange={e => setEstornando({ ...estornando, motivo: e.target.value })} /></label>
            </div>
            <div className="botoes">
              <button type="button" onClick={() => setEstornando(null)}>Voltar</button>
              <button type="submit" className="perigo">Estornar</button>
            </div>
          </form>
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
