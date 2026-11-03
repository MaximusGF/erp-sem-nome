import { useCallback, useEffect, useState } from 'react'
import { api, baixar, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useContas() {
  const [contas, setContas] = useState<any[]>([])
  useEffect(() => { api<any[]>('/contabil/contas').then(cs => setContas(cs.filter(c => c.tipo === 'ANALITICA'))).catch(() => undefined) }, [])
  return contas
}
const SelectConta = ({ contas, value, onChange }: { contas: any[]; value: any; onChange: (v: number) => void }) => (
  <select value={value ?? ''} onChange={e => onChange(Number(e.target.value))}>
    <option value="">Conta…</option>{contas.map(c => <option key={c.id} value={c.id}>{c.codigo} {c.descricao}</option>)}
  </select>
)

// ---- Painel contábil (ERP-0154) -----------------------------------------------------------

export function PainelContabil() {
  const [ano, setAno] = useState(new Date().getFullYear())
  const [mes, setMes] = useState(new Date().getMonth() + 1)
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/contabil/painel?ano=${ano}&mes=${mes}`).then(setD).catch(e => setErro(e.message)) }, [ano, mes])
  const Kpi = ({ r, v, moeda = true, alerta = false }: { r: string; v: any; moeda?: boolean; alerta?: boolean }) =>
    <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{moeda ? brl(v) : String(v)}</div></div>
  return (
    <>
      <div className="topo"><h1>Painel contábil</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label className="campo">Mês<input type="number" min={1} max={12} value={mes} onChange={e => setMes(Number(e.target.value))} /></label>
        <label className="campo">Ano<input type="number" value={ano} onChange={e => setAno(Number(e.target.value))} /></label>
      </div>
      {d && <div className="cards">
        <Kpi r="Receita bruta do mês" v={d.receita_bruta_mes} /><Kpi r="Resultado do mês" v={d.resultado_mes} alerta={d.resultado_mes < 0} />
        <Kpi r="Resultado do ano" v={d.resultado_ano} alerta={d.resultado_ano < 0} /><Kpi r="Ativo" v={d.ativo} />
        <Kpi r="Passivo" v={d.passivo} /><Kpi r="Patrimônio líquido" v={d.patrimonio_liquido} />
        <Kpi r="Lançamentos no mês" v={d.lancamentos_mes} moeda={false} />
        <Kpi r="Lotes pendentes" v={d.lotes_pendentes} moeda={false} alerta={d.lotes_pendentes > 0} />
        <Kpi r="Conciliações pendentes" v={d.conciliacoes_pendentes} moeda={false} alerta={d.conciliacoes_pendentes > 0} />
        <Kpi r="Balanço fecha" v={d.balanco_fecha ? 'sim' : 'não'} moeda={false} alerta={!d.balanco_fecha} />
      </div>}
    </>
  )
}

// ---- Lotes de contabilização (ERP-0157) ---------------------------------------------------

export function Lotes() {
  const contas = useContas()
  const [lotes, setLotes] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [conferencia, setConferencia] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/contabil/lotes').then(setLotes).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const vazio = () => ({ data: hoje(), historico: '', debito: null, credito: null, valor: '' })
  return (
    <>
      <div className="topo"><h1>Lotes de contabilização</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setNovo({ descricao: '', itens: [vazio()] })}>Novo lote</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">O lote só entra no razão quando efetivado — tudo ou nada. A conferência valida cada lançamento (período,
        conta analítica, centro de custo, débito = crédito) sem gravar.</p>
      {conferencia && <div className={conferencia.conferido ? 'ok' : 'erro'}>
        Lote {conferencia.lote_id}: {conferencia.lancamentos} lançamento(s), débitos {brl(conferencia.total_debitos)}.
        {conferencia.erros.map((e: any) => <div key={e.item}>Item {e.item} ({e.historico}): {e.erro}</div>)}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Descrição</th><th className="num">Lançamentos</th><th className="num">Total</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lotes.map(l => (
          <tr key={l.id}><td>{l.numero}</td><td>{l.descricao}</td><td className="num">{l.quantidade}</td><td className="num">{brl(l.total)}</td>
            <td><span className={`status ${l.estado === 'EFETIVADO' ? 'FATURADO' : ['CANCELADO', 'ESTORNADO'].includes(l.estado) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(l.estado)}</span></td>
            <td className="acoes">
              {['ABERTO', 'CONFERIDO'].includes(l.estado) && <>
                <button className="pequeno" onClick={() => tentar(async () => setConferencia(await api(`/contabil/lotes/${l.id}/conferir`, { method: 'POST' })), setErro, carregar)}>Conferir</button>
                {l.estado === 'CONFERIDO' && <button className="pequeno primario" onClick={() => tentar(() => api(`/contabil/lotes/${l.id}/efetivar`, { method: 'POST' }), setErro, carregar)}>Efetivar</button>}
                <button className="pequeno" onClick={() => tentar(() => api(`/contabil/lotes/${l.id}/cancelar`, { method: 'POST' }), setErro, carregar)}>Cancelar</button>
              </>}
              {l.estado === 'EFETIVADO' && <button className="pequeno" onClick={() => tentar(() => api(`/contabil/lotes/${l.id}/estornar`, { method: 'POST' }), setErro, carregar)}>Estornar</button>}
            </td></tr>
        ))}</tbody>
      </table>{lotes.length === 0 && <div className="vazio">Nenhum lote.</div>}</div>
      {novo && (
        <Modal titulo="Novo lote" onFechar={() => setNovo(null)} largo>
          <div className="form"><label className="span4">Descrição<input value={novo.descricao} onChange={e => setNovo({ ...novo, descricao: e.target.value })} /></label></div>
          <div className="tabela" style={{ marginTop: 8 }}><table>
            <thead><tr><th>Data</th><th>Histórico</th><th>Débito</th><th>Crédito</th><th className="num">Valor</th><th></th></tr></thead>
            <tbody>{novo.itens.map((it: any, i: number) => {
              const set = (k: string, v: any) => setNovo({ ...novo, itens: novo.itens.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
              return (
                <tr key={i}><td><input type="date" value={it.data} onChange={e => set('data', e.target.value)} /></td>
                  <td><input value={it.historico} onChange={e => set('historico', e.target.value)} /></td>
                  <td><SelectConta contas={contas} value={it.debito} onChange={v => set('debito', v)} /></td>
                  <td><SelectConta contas={contas} value={it.credito} onChange={v => set('credito', v)} /></td>
                  <td className="num"><input type="number" step="0.01" value={it.valor} onChange={e => set('valor', e.target.value)} /></td>
                  <td><button className="pequeno" onClick={() => setNovo({ ...novo, itens: novo.itens.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
              )
            })}</tbody>
          </table></div>
          <div className="botoes">
            <button onClick={() => setNovo({ ...novo, itens: [...novo.itens, vazio()] })}>Adicionar lançamento</button>
            <button className="primario" onClick={() => tentar(() => api('/contabil/lotes', { body: { descricao: novo.descricao, itens: novo.itens.map((it: any) => ({
              data: it.data, historico: it.historico, partidas: [{ conta_id: it.debito, tipo: 'D', valor: Number(it.valor) }, { conta_id: it.credito, tipo: 'C', valor: Number(it.valor) }] })) } }),
            setErro, () => { setNovo(null); carregar() })}>Criar lote</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Provisões e apropriação por competência (ERP-0166) -------------------------------------

export function Competencia() {
  const contas = useContas()
  const [lista, setLista] = useState<any[]>([])
  const [nova, setNova] = useState<any | null>(null)
  const [comp, setComp] = useState(hoje().slice(0, 7))
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/contabil/competencia').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const nome = (id: number) => { const c = contas.find(x => x.id === id); return c ? `${c.codigo} ${c.descricao}` : id }
  return (
    <>
      <div className="topo"><h1>Provisões e competência</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <input type="month" value={comp} onChange={e => setComp(e.target.value)} />
          <button onClick={() => tentar(async () => { const r = await api<any>('/contabil/competencia/gerar', { body: { competencia: comp } }); setMsg(`${r.lancamentos} lançamento(s), ${brl(r.valor)}.`) }, setErro, carregar)}>Lançar competência</button>
          <button className="primario" onClick={() => setNova({ tipo: 'PROVISAO', descricao: '', conta_debito_id: null, conta_credito_id: null, valor_total: '', parcelas: 12, competencia_inicial: comp })}>Nova programação</button>
        </div></div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <p className="muted">Provisão (férias, 13º, contingência) ou apropriação de despesa paga antecipadamente: o valor é distribuído
        pelas competências e lançado no último dia de cada mês. Lançar de novo a mesma competência não duplica.</p>
      <div className="tabela"><table>
        <thead><tr><th>Tipo</th><th>Descrição</th><th>Débito</th><th>Crédito</th><th className="num">Total</th><th>Parcelas</th><th className="num">Lançado</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id}><td>{p.tipo}</td><td>{p.descricao}</td><td>{nome(p.conta_debito_id)}</td><td>{nome(p.conta_credito_id)}</td>
          <td className="num">{brl(p.valor_total)}</td><td>{p.lancadas}/{p.parcelas} desde {p.competencia_inicial}</td><td className="num">{brl(p.valor_lancado)}</td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma programação.</div>}</div>
      {nova && (
        <Modal titulo="Nova programação" onFechar={() => setNova(null)}>
          <div className="form">
            <label className="span1">Tipo<select value={nova.tipo} onChange={e => setNova({ ...nova, tipo: e.target.value })}><option>PROVISAO</option><option>APROPRIACAO</option></select></label>
            <label className="span3">Descrição<input value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
            <label className="span2">Débito<SelectConta contas={contas} value={nova.conta_debito_id} onChange={v => setNova({ ...nova, conta_debito_id: v })} /></label>
            <label className="span2">Crédito<SelectConta contas={contas} value={nova.conta_credito_id} onChange={v => setNova({ ...nova, conta_credito_id: v })} /></label>
            <label className="span1">Valor total<input type="number" step="0.01" value={nova.valor_total} onChange={e => setNova({ ...nova, valor_total: e.target.value })} /></label>
            <label className="span1">Parcelas<input type="number" min={1} value={nova.parcelas} onChange={e => setNova({ ...nova, parcelas: Number(e.target.value) })} /></label>
            <label className="span2">Competência inicial<input type="month" value={nova.competencia_inicial} onChange={e => setNova({ ...nova, competencia_inicial: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/contabil/competencia', { body: { ...nova, valor_total: Number(nova.valor_total) } }), setErro, () => { setNova(null); carregar() })}>Salvar</button></div>
        </Modal>
      )}
    </>
  )
}

// ---- Conciliação contábil (ERP-0165) ------------------------------------------------------

export function ConciliacaoContabil() {
  const [data, setData] = useState(hoje())
  const [linhas, setLinhas] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`/contabil/conciliacao?data_base=${data}`).then(setLinhas).catch(e => setErro(e.message)) }, [data])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Conciliação contábil</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Saldo das contas contábeis × o controle auxiliar do ERP: títulos em aberto, adiantamentos não alocados,
        saldos bancários e estoque (posição atual). Diferença sem explicação fica pendente para o fechamento.</p>
      <div className="filtros"><label className="campo">Data-base<input type="date" value={data} onChange={e => setData(e.target.value)} /></label></div>
      <div className="tabela"><table>
        <thead><tr><th>Conta</th><th>Auxiliar</th><th className="num">Contábil</th><th className="num">Auxiliar</th><th className="num">Diferença</th><th>Situação</th><th></th></tr></thead>
        <tbody>{linhas.map(l => (
          <tr key={l.conta_id}><td>{l.conta}</td><td className="muted" style={{ whiteSpace: 'normal' }}>{l.auxiliar}</td>
            <td className="num">{brl(l.saldo_contabil)}</td><td className="num">{brl(l.saldo_auxiliar)}</td>
            <td className="num"><strong>{brl(l.diferenca)}</strong></td>
            <td><span className={`status ${l.situacao === 'CONCILIADA' ? 'FATURADO' : l.situacao === 'JUSTIFICADA' ? 'PARCIAL' : 'CANCELADO'}`}>{rotuloCodigo(l.situacao)}</span>
              {l.justificativa && <div className="muted">{l.justificativa}</div>}</td>
            <td className="acoes">{l.situacao !== 'CONCILIADA' && <button className="pequeno" onClick={async () => {
              const j = await pedirTexto('Justificativa da diferença'); if (j) tentar(() => api('/contabil/conciliacao/justificar', { body: { conta_id: l.conta_id, data_base: data, justificativa: j } }), setErro, carregar)
            }}>Justificar</button>}</td></tr>
        ))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Nenhuma conta com controle auxiliar parametrizada.</div>}</div>
    </>
  )
}

// ---- Fechamento assistido e reabertura (ERP-0169) ----------------------------------------------

export function FechamentoContabil() {
  const agora = new Date()
  const [ano, setAno] = useState(agora.getFullYear())
  const [mes, setMes] = useState(agora.getMonth() + 1)
  const [chk, setChk] = useState<any | null>(null)
  const [reaberturas, setReaberturas] = useState<any[]>([])
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api(`/contabil/fechamento?ano=${ano}&mes=${mes}`).then(setChk).catch(e => setErro(e.message))
    api<any[]>('/contabil/periodos/reaberturas').then(setReaberturas).catch(() => undefined)
  }, [ano, mes])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Fechamento contábil</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {msg && <div className="aviso">{msg}</div>}
      <div className="filtros">
        <label className="campo">Mês<input type="number" min={1} max={12} value={mes} onChange={e => setMes(Number(e.target.value))} /></label>
        <label className="campo">Ano<input type="number" value={ano} onChange={e => setAno(Number(e.target.value))} /></label>
        {chk && <div className="muted">Período {chk.periodo_fechado ? 'fechado' : 'aberto'}</div>}
      </div>
      {chk && <div className="tabela"><table>
        <thead><tr><th></th><th>Etapa</th><th>Detalhe</th></tr></thead>
        <tbody>{chk.passos.map((p: any) => <tr key={p.codigo}><td>{p.ok ? '✓' : '✗'}</td><td>{p.link ? <a href={p.link}>{p.descricao}</a> : p.descricao}</td><td className="muted">{p.detalhe}</td></tr>)}</tbody>
      </table></div>}
      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        {chk && !chk.periodo_fechado && <button className="primario" onClick={async () => {
          const motivo = chk.pronto ? null : await pedirTexto('Há pendências. Motivo para fechar mesmo assim:')
          if (!chk.pronto && !motivo) return
          tentar(async () => { await api('/contabil/fechamento', { body: { ano, mes, forcar: !chk.pronto, motivo } }); setMsg('Período fechado.') }, setErro, carregar)
        }}>Fechar período</button>}
        {chk?.periodo_fechado && <button onClick={async () => {
          const motivo = await pedirTexto('Motivo da reabertura (fica registrado)')
          if (motivo) tentar(async () => { await api('/contabil/periodos/reabrir', { body: { ano, mes, motivo } }); setMsg('Período reaberto.') }, setErro, carregar)
        }}>Reabrir período</button>}
      </div>
      <h2 style={{ marginTop: 16 }}>Reaberturas</h2>
      <div className="tabela"><table>
        <thead><tr><th>Competência</th><th>Motivo</th><th>Reaberto em</th><th>Refechado em</th><th>Lançamentos no período reaberto</th></tr></thead>
        <tbody>{reaberturas.map(r => <tr key={r.id}><td>{r.competencia}</td><td style={{ whiteSpace: 'normal' }}>{r.motivo}</td>
          <td>{new Date(r.reaberto_em).toLocaleString('pt-BR')}</td><td>{r.refechado_em ? new Date(r.refechado_em).toLocaleString('pt-BR') : 'aberto'}</td>
          <td>{r.lancamentos.join(', ') || '—'}</td></tr>)}</tbody>
      </table>{reaberturas.length === 0 && <div className="vazio">Nenhuma reabertura.</div>}</div>
    </>
  )
}

// ---- Demonstrações: DFC e DMPL (ERP-0164) e Diário/ECD (ERP-0159) -------------------------------

export function Demonstracoes() {
  const [de, setDe] = useState(`${new Date().getFullYear()}-01-01`)
  const [ate, setAte] = useState(hoje())
  const [aba, setAba] = useState('DFC')
  const [dfc, setDfc] = useState<any | null>(null)
  const [dmpl, setDmpl] = useState<any | null>(null)
  const [diario, setDiario] = useState<any[] | null>(null)
  const [ecd, setEcd] = useState<any>({ ano: new Date().getFullYear(), nire: '', contador: { nome: '', cpf: '', crc: '' }, responsavel: { nome: '', cpf: '' } })
  const [conf, setConf] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    setErro('')
    if (aba === 'DFC') api(`/contabil/dfc?de=${de}&ate=${ate}`).then(setDfc).catch(e => setErro(e.message))
    if (aba === 'DMPL') api(`/contabil/dmpl?de=${de}&ate=${ate}`).then(setDmpl).catch(e => setErro(e.message))
    if (aba === 'DIARIO') api<any[]>(`/contabil/diario?de=${de}&ate=${ate}`).then(setDiario).catch(e => setErro(e.message))
  }, [aba, de, ate])
  const NOMES: Record<string, string> = { OPERACIONAL: 'Atividades operacionais', INVESTIMENTO: 'Atividades de investimento', FINANCIAMENTO: 'Atividades de financiamento' }
  return (
    <>
      <div className="topo"><h1>Demonstrações e livros</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="chips" style={{ marginBottom: 12 }}>{['DFC', 'DMPL', 'DIARIO', 'ECD'].map(a => <button key={a} className={`chip${aba === a ? ' on' : ''}`} onClick={() => setAba(a)}>{a === 'DIARIO' ? 'Diário' : a}</button>)}</div>
      {aba !== 'ECD' && <div className="filtros">
        <label className="campo">De<input type="date" value={de} onChange={e => setDe(e.target.value)} /></label>
        <label className="campo">Até<input type="date" value={ate} onChange={e => setAte(e.target.value)} /></label></div>}
      {aba === 'DFC' && dfc && <>
        <p className="muted">Método direto: cada movimento das contas de caixa é classificado pela contrapartida. Caixa inicial
          {' '}{brl(dfc.caixa_inicial)} + variação {brl(dfc.variacao_caixa)} = final {brl(dfc.caixa_final)} {dfc.confere ? '✓' : '✗'}</p>
        {Object.entries(dfc.atividades).map(([k, a]: [string, any]) => (
          <div key={k} style={{ marginBottom: 12 }}><h3>{NOMES[k]} — {brl(a.total)}</h3>
            <div className="tabela"><table><tbody>{a.itens.map((i: any) => <tr key={i.conta}><td>{i.conta}</td><td className="num">{brl(i.valor)}</td></tr>)}</tbody></table></div></div>
        ))}
      </>}
      {aba === 'DMPL' && dmpl && <div className="tabela"><table>
        <thead><tr><th>Conta</th><th className="num">Saldo inicial</th><th className="num">Aumentos</th><th className="num">Reduções</th><th className="num">Saldo final</th></tr></thead>
        <tbody>{dmpl.linhas.map((l: any) => <tr key={l.conta}><td>{l.conta}</td><td className="num">{brl(l.saldo_inicial)}</td><td className="num">{brl(l.aumentos)}</td>
          <td className="num">{brl(l.reducoes)}</td><td className="num">{brl(l.saldo_final)}</td></tr>)}
          <tr><td>Resultado do período {dmpl.resultado_apurado ? '(já apurado)' : '(não apurado)'}</td><td /><td /><td /><td className="num">{brl(dmpl.resultado_do_periodo)}</td></tr>
          <tr><td><strong>Patrimônio líquido com o resultado</strong></td><td className="num">{brl(dmpl.saldo_inicial)}</td><td /><td /><td className="num"><strong>{brl(dmpl.patrimonio_com_resultado)}</strong></td></tr></tbody>
      </table></div>}
      {aba === 'DIARIO' && diario && <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Data</th><th>Histórico</th><th>Conta</th><th className="num">Débito</th><th className="num">Crédito</th></tr></thead>
        <tbody>{diario.flatMap(l => l.partidas.map((p: any, i: number) => (
          <tr key={`${l.numero}-${i}`}><td>{i === 0 ? l.numero : ''}</td><td>{i === 0 ? dataBR(l.data) : ''}</td><td>{i === 0 ? l.historico : ''}</td>
            <td>{p.conta}</td><td className="num">{p.tipo === 'D' ? brl(p.valor) : ''}</td><td className="num">{p.tipo === 'C' ? brl(p.valor) : ''}</td></tr>)))}</tbody>
      </table></div>}
      {aba === 'ECD' && <>
        <p className="muted">ECD do exercício (livro Diário geral). Valide no PGE da ECD antes de transmitir; a autenticação é o recibo do SPED.</p>
        <div className="form card">
          <label className="span1">Ano<input type="number" value={ecd.ano} onChange={e => setEcd({ ...ecd, ano: Number(e.target.value) })} /></label>
          <label className="span1">NIRE<input value={ecd.nire} onChange={e => setEcd({ ...ecd, nire: e.target.value })} /></label>
          <label className="span2">Contador<input value={ecd.contador.nome} onChange={e => setEcd({ ...ecd, contador: { ...ecd.contador, nome: e.target.value } })} /></label>
          <label className="span1">CPF do contador<input value={ecd.contador.cpf} onChange={e => setEcd({ ...ecd, contador: { ...ecd.contador, cpf: e.target.value.replace(/\D/g, '') } })} /></label>
          <label className="span1">CRC<input value={ecd.contador.crc} onChange={e => setEcd({ ...ecd, contador: { ...ecd.contador, crc: e.target.value } })} /></label>
          <label className="span1">Responsável legal<input value={ecd.responsavel.nome} onChange={e => setEcd({ ...ecd, responsavel: { ...ecd.responsavel, nome: e.target.value } })} /></label>
          <label className="span1">CPF do responsável<input value={ecd.responsavel.cpf} onChange={e => setEcd({ ...ecd, responsavel: { ...ecd.responsavel, cpf: e.target.value.replace(/\D/g, '') } })} /></label>
        </div>
        <div className="botoes" style={{ justifyContent: 'flex-start' }}>
          <button onClick={() => tentar(async () => setConf(await api('/contabil/ecd?conferir=true', { body: ecd })), setErro)}>Conferir estrutura</button>
          <button className="primario" onClick={() => tentar(() => baixar('/contabil/ecd', { body: ecd }), setErro)}>Baixar ECD</button>
        </div>
        {conf && <div className={conf.valido ? 'ok' : 'erro'}>{conf.linhas} linhas — {conf.valido ? 'estrutura conferida' : conf.erros.join('; ')}</div>}
      </>}
    </>
  )
}

// ---- Consolidação (ERP-0167) ----------------------------------------------------------------

export function Consolidacao() {
  const [coligadas, setColigadas] = useState<any[]>([])
  const [marcadas, setMarcadas] = useState<number[]>([])
  const [data, setData] = useState(hoje())
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>('/coligadas').then(cs => { setColigadas(cs); setMarcadas(cs.map(c => c.id)) }).catch(e => setErro(e.message)) }, [])
  return (
    <>
      <div className="topo"><h1>Consolidação</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Soma os balancetes por código de conta e elimina os saldos entre as empresas do grupo (títulos em aberto
        cujo parceiro é filial de outra coligada) mais os ajustes manuais de eliminação.</p>
      <div className="filtros">
        {coligadas.map(c => <label key={c.id} className="check"><input type="checkbox" checked={marcadas.includes(c.id)}
          onChange={() => setMarcadas(m => m.includes(c.id) ? m.filter(x => x !== c.id) : [...m, c.id])} />{c.codigo} {c.nome_fantasia ?? c.razao_social}</label>)}
        <label className="campo">Data-base<input type="date" value={data} onChange={e => setData(e.target.value)} /></label>
        <button className="primario" onClick={() => tentar(async () => setD(await api('/contabil/consolidacao', { body: { coligadas: marcadas, data_base: data } })), setErro)}>Consolidar</button>
      </div>
      {d && <>
        <p className="muted">Total eliminado: {brl(d.total_eliminado)}</p>
        <div className="tabela"><table>
          <thead><tr><th>Conta</th>{Object.entries(d.coligadas).map(([id, n]) => <th key={id} className="num">{String(n)}</th>)}<th className="num">Soma</th><th className="num">Eliminação</th><th className="num">Consolidado</th></tr></thead>
          <tbody>{d.linhas.map((l: any) => <tr key={l.codigo}><td>{l.codigo} {l.descricao}</td>
            {Object.keys(d.coligadas).map(id => <td key={id} className="num">{l.por_empresa[id] !== undefined ? brl(l.por_empresa[id]) : ''}</td>)}
            <td className="num">{brl(l.soma)}</td><td className="num">{l.eliminacao ? brl(l.eliminacao) : ''}</td><td className="num"><strong>{brl(l.consolidado)}</strong></td></tr>)}</tbody>
        </table></div>
        {d.eliminacoes.length > 0 && <><h3>Eliminações</h3><ul>{d.eliminacoes.map((e: any, i: number) => <li key={i}>{e.origem} · {e.codigo_conta} · {brl(e.valor)} — {e.historico}</li>)}</ul></>}
      </>}
    </>
  )
}
