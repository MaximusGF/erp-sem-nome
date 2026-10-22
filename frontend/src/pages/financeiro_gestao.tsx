import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'

const CLASSE: Record<string, string> = {
  PROGRAMADA: 'ABERTO', PAGA: 'BAIXADO', CANCELADA: 'CANCELADO', SUBSTITUIDA: '',
  ATIVO: 'ABERTO', LIQUIDADO: 'BAIXADO', CANCELADO: 'CANCELADO',
  ABERTA: 'ABERTO', ENVIADA: 'EM_APROVACAO', APROVADA: 'APROVADA', REPROVADA: 'REPROVADA', ENCERRADA: 'BAIXADO',
}
const Marca = ({ e }: { e: string }) => <span className={`status ${CLASSE[e] ?? e}`}>{e}</span>
const FORMAS = ['TED', 'PIX', 'BOLETO', 'DINHEIRO', 'CHEQUE', 'DEBITO_AUTOMATICO', 'OUTROS']

function useListas() {
  const [contas, setContas] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  useEffect(() => {
    api<any[]>('/financeiro/contas').then(setContas).catch(() => undefined)
    api<any[]>('/filiais').then(setFiliais).catch(() => undefined)
  }, [])
  return { contas, filiais }
}

async function tentar(acao: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await acao(); depois?.() } catch (e: any) { setErro(e.message) }
}

// ---- Programação de pagamentos (ERP-0096) ------------------------------------------

export function ProgramacaoPagamentos() {
  const { contas } = useListas()
  const [de, setDe] = useState(hoje())
  const [ate, setAte] = useState(hoje(30))
  const [agenda, setAgenda] = useState<any[]>([])
  const [abertos, setAbertos] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [reprog, setReprog] = useState<any | null>(null)
  const [resultado, setResultado] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<any[]>(`/financeiro/programacoes/agenda?de=${de}&ate=${ate}`).then(setAgenda).catch(e => setErro(e.message))
    api<any[]>('/financeiro/titulos?tipo=PAGAR&status=PENDENTE').then(setAbertos).catch(() => undefined)
  }, [de, ate])
  useEffect(carregar, [carregar])

  const total = agenda.reduce((s, d) => s + Number(d.total), 0)

  return (
    <>
      <div className="topo">
        <h1>Programação de pagamentos</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => tentar(async () => setResultado(await api('/financeiro/programacoes/executar-do-dia',
            { body: { data: hoje() } })), setErro, carregar)}>Executar o programado até hoje</button>
          <button className="primario" onClick={() => setForm({
            titulo_id: abertos[0]?.id, conta_bancaria_id: contas[0]?.id, data_programada: hoje(1),
            valor: '', forma_pagamento: 'TED', prioridade: 3 })}>Programar título</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        Programar reserva o saldo do título para uma data e conta; nada é pago antes da execução. Reprogramar cria
        uma nova versão e guarda a anterior. Na execução o título é conferido de novo — se mudou, a programação volta
        rejeitada com o motivo.
      </p>
      {resultado && (
        <div className="aviso">
          {resultado.pagas.length} pagamento(s) executado(s).
          {resultado.rejeitadas.map((r: any) => <div key={r.programacao_id}>Programação {r.programacao_id}: {r.motivo}</div>)}
        </div>
      )}
      <div className="filtros">
        <label className="campo">De<input type="date" value={de} onChange={e => setDe(e.target.value)} /></label>
        <label className="campo">Até<input type="date" value={ate} onChange={e => setAte(e.target.value)} /></label>
        <div className="muted">Total programado no período: <strong>{brl(total)}</strong></div>
      </div>
      <div className="agenda">
        {agenda.map(d => (
          <div key={d.data} className="card">
            <div className="agenda-dia"><strong>{dataBR(d.data)}</strong><span>{brl(d.total)}</span></div>
            <table>
              <tbody>
                {d.itens.map((i: any) => (
                  <tr key={i.programacao_id}>
                    <td>{i.parceiro}<div className="muted">{i.documento} · venc. {dataBR(i.vencimento)} · prioridade {i.prioridade}</div></td>
                    <td className="num">{brl(i.valor)}</td>
                    <td className="acoes">
                      <button className="pequeno" onClick={() => tentar(() => api(
                        `/financeiro/programacoes/${i.programacao_id}/executar`, { body: { data: hoje() } }),
                        setErro, carregar)}>Pagar</button>
                      <button className="pequeno" onClick={() => setReprog({ id: i.programacao_id,
                        data_programada: d.data, motivo: '' })}>Reprogramar</button>
                      <button className="pequeno" onClick={() => {
                        const motivo = prompt('Motivo do cancelamento')
                        if (motivo) tentar(() => api(`/financeiro/programacoes/${i.programacao_id}/cancelar`,
                          { body: { motivo } }), setErro, carregar)
                      }}>Cancelar</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
        {agenda.length === 0 && <div className="vazio">Nada programado no período.</div>}
      </div>

      {form && (
        <Modal titulo="Programar pagamento" onFechar={() => setForm(null)}>
          <div className="form">
            <label className="span4">Título a pagar
              <select value={form.titulo_id ?? ''} onChange={e => setForm({ ...form, titulo_id: Number(e.target.value) })}>
                {abertos.map(t => <option key={t.id} value={t.id}>
                  {t.parceiro_nome} · {t.prefixo}{t.numero}/{t.parcela} · venc. {dataBR(t.vencimento)} · {brl(t.saldo)}
                </option>)}
              </select></label>
            <label className="span2">Conta de pagamento
              <select value={form.conta_bancaria_id ?? ''}
                onChange={e => setForm({ ...form, conta_bancaria_id: Number(e.target.value) })}>
                {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}
              </select></label>
            <label className="span1">Data<input type="date" value={form.data_programada}
              onChange={e => setForm({ ...form, data_programada: e.target.value })} /></label>
            <label className="span1">Forma
              <select value={form.forma_pagamento} onChange={e => setForm({ ...form, forma_pagamento: e.target.value })}>
                {FORMAS.map(f => <option key={f}>{f}</option>)}
              </select></label>
            <label className="span2">Valor (vazio = todo o saldo)<input type="number" step="0.01" value={form.valor}
              onChange={e => setForm({ ...form, valor: e.target.value })} /></label>
            <label className="span2">Prioridade (1 = primeiro)
              <select value={form.prioridade} onChange={e => setForm({ ...form, prioridade: Number(e.target.value) })}>
                {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n}</option>)}
              </select></label>
          </div>
          <div className="botoes">
            <button onClick={() => setForm(null)}>Fechar</button>
            <button className="primario" onClick={() => tentar(() => api('/financeiro/programacoes', {
              body: { ...form, valor: form.valor === '' ? null : Number(form.valor) } }),
              setErro, () => { setForm(null); carregar() })}>Programar</button>
          </div>
        </Modal>
      )}
      {reprog && (
        <Modal titulo={`Reprogramar ${reprog.id}`} onFechar={() => setReprog(null)} estreito>
          <div className="form">
            <label className="span2">Nova data<input type="date" value={reprog.data_programada}
              onChange={e => setReprog({ ...reprog, data_programada: e.target.value })} /></label>
            <label className="span4">Motivo<input value={reprog.motivo}
              onChange={e => setReprog({ ...reprog, motivo: e.target.value })} /></label>
          </div>
          <div className="botoes">
            <button onClick={() => setReprog(null)}>Fechar</button>
            <button className="primario" onClick={() => tentar(() => api(`/financeiro/programacoes/${reprog.id}/reprogramar`,
              { body: { data_programada: reprog.data_programada, motivo: reprog.motivo } }),
              setErro, () => { setReprog(null); carregar() })}>Reprogramar</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Cobrança e inadimplência (ERP-0105) ---------------------------------------------

const TIPOS_OCORRENCIA = ['CONTATO', 'AVISO', 'NEGOCIACAO', 'PROMESSA', 'PROTESTO', 'NEGATIVACAO', 'OUTRA']

export function Cobranca() {
  const [carteira, setCarteira] = useState<any[]>([])
  const [agendaHoje, setAgendaHoje] = useState<any[]>([])
  const [titulo, setTitulo] = useState<any | null>(null)
  const [historico, setHistorico] = useState<any[]>([])
  const [nova, setNova] = useState<any>({})
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<any[]>('/financeiro/cobranca/carteira').then(setCarteira).catch(e => setErro(e.message))
    api<any[]>(`/financeiro/cobranca/ocorrencias?pendentes_ate=${hoje()}`).then(setAgendaHoje).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])

  const abrir = (linha: any) => {
    setTitulo(linha)
    setNova({ tipo: 'CONTATO', descricao: '', data: hoje(), contato: '', proxima_acao: hoje(3) })
    api<any[]>(`/financeiro/cobranca/ocorrencias?titulo_id=${linha.titulo_id}`).then(setHistorico)
  }

  const registrar = () => tentar(() => api('/financeiro/cobranca/ocorrencias', { body: {
    ...nova, titulo_id: titulo.titulo_id, contato: nova.contato || null,
    valor_prometido: nova.valor_prometido ? Number(nova.valor_prometido) : null,
    data_promessa: nova.data_promessa || null, proxima_acao: nova.proxima_acao || null } }),
  setErro, () => { abrir(titulo); carregar() })

  const atraso = carteira.reduce((s, c) => s + Number(c.saldo), 0)
  return (
    <>
      <div className="topo"><h1>Cobrança e inadimplência</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="cards">
        <div className="card kpi alerta"><div className="rotulo">Vencido em cobrança</div><div className="valor">{brl(atraso)}</div></div>
        <div className="card kpi"><div className="rotulo">Títulos em atraso</div><div className="valor">{carteira.length}</div></div>
        <div className="card kpi"><div className="rotulo">Ações agendadas até hoje</div><div className="valor">{agendaHoje.length}</div></div>
        <div className="card kpi"><div className="rotulo">Promessas quebradas</div>
          <div className="valor">{carteira.filter(c => c.promessa_vencida).length}</div></div>
      </div>
      <div className="tabela">
        <table>
          <thead><tr><th>Cliente</th><th>Documento</th><th>Vencimento</th><th className="num">Dias</th>
            <th className="num">Saldo</th><th className="num">Atualizado</th><th>Última ação</th><th>Próxima ação</th><th></th></tr></thead>
          <tbody>
            {carteira.map(c => (
              <tr key={c.titulo_id}>
                <td>{c.parceiro}</td><td>{c.documento}</td><td>{dataBR(c.vencimento)}</td>
                <td className="num">{c.dias_atraso}</td><td className="num">{brl(c.saldo)}</td>
                <td className="num">{brl(c.saldo_atualizado)}</td>
                <td>{c.ultima_ocorrencia ? `${c.ultima_ocorrencia} em ${dataBR(c.ultima_data)}` : '—'}
                  {c.promessa_vencida && <span className="status CANCELADO" style={{ marginLeft: 6 }}>promessa vencida</span>}</td>
                <td>{dataBR(c.proxima_acao) || '—'}</td>
                <td className="acoes"><button className="pequeno" onClick={() => abrir(c)}>Cobrar</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {carteira.length === 0 && <div className="vazio">Nenhum título a receber vencido.</div>}
      </div>

      {titulo && (
        <Modal titulo={`Cobrança — ${titulo.parceiro} · ${titulo.documento}`} onFechar={() => setTitulo(null)} largo>
          <p className="muted">Saldo {brl(titulo.saldo)} · atualizado {brl(titulo.saldo_atualizado)} · {titulo.dias_atraso} dias de atraso</p>
          <div className="form">
            <label className="span1">Tipo
              <select value={nova.tipo} onChange={e => setNova({ ...nova, tipo: e.target.value })}>
                {TIPOS_OCORRENCIA.map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span1">Data<input type="date" value={nova.data} onChange={e => setNova({ ...nova, data: e.target.value })} /></label>
            <label className="span2">Contato<input value={nova.contato} onChange={e => setNova({ ...nova, contato: e.target.value })} /></label>
            <label className="span4">Descrição<input value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
            {nova.tipo === 'PROMESSA' && <>
              <label className="span2">Valor prometido<input type="number" step="0.01" value={nova.valor_prometido ?? ''}
                onChange={e => setNova({ ...nova, valor_prometido: e.target.value })} /></label>
              <label className="span2">Data prometida<input type="date" value={nova.data_promessa ?? ''}
                onChange={e => setNova({ ...nova, data_promessa: e.target.value })} /></label>
            </>}
            <label className="span2">Próxima ação<input type="date" value={nova.proxima_acao ?? ''}
              onChange={e => setNova({ ...nova, proxima_acao: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={registrar}>Registrar ocorrência</button></div>
          <h3>Histórico de cobrança</h3>
          <div className="tabela">
            <table>
              <thead><tr><th>Data</th><th>Tipo</th><th>Descrição</th><th>Contato</th><th className="num">Prometido</th><th>Próxima</th></tr></thead>
              <tbody>
                {historico.map(h => (
                  <tr key={h.id}><td>{dataBR(h.data)}</td><td>{h.tipo}</td><td>{h.descricao}</td><td>{h.contato ?? ''}</td>
                    <td className="num">{h.valor_prometido ? brl(h.valor_prometido) : ''}</td><td>{dataBR(h.proxima_acao)}</td></tr>
                ))}
              </tbody>
            </table>
            {historico.length === 0 && <div className="vazio">Sem ocorrências.</div>}
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Aging (ERP-0115) -----------------------------------------------------------------

const FAIXAS: [string, string][] = [['a_vencer', 'A vencer'], ['1_30', '1–30'], ['31_60', '31–60'], ['61_90', '61–90'],
  ['91_180', '91–180'], ['acima_180', '> 180']]

export function Aging() {
  const [tipo, setTipo] = useState('RECEBER')
  const [base, setBase] = useState(hoje())
  const [pdd, setPdd] = useState('')
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    setErro('')
    const qs = new URLSearchParams({ tipo, data_base: base })
    if (pdd.split(';').length === FAIXAS.length) qs.set('pdd', pdd)
    api(`/financeiro/aging?${qs}`).then(setD).catch(e => setErro(e.message))
  }, [tipo, base, pdd])
  return (
    <>
      <div className="topo"><h1>Aging financeiro</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label className="campo">Carteira
          <select value={tipo} onChange={e => setTipo(e.target.value)}>
            <option value="RECEBER">A receber</option><option value="PAGAR">A pagar</option>
          </select></label>
        <label className="campo">Data-base<input type="date" value={base} onChange={e => setBase(e.target.value)} /></label>
        <label className="campo">Provisão p/ perdas por faixa (%; separado por ;)
          <input placeholder="0;5;10;30;50;100" value={pdd} onChange={e => setPdd(e.target.value)} /></label>
        {d && <div className="muted">Vencido: <strong>{d.percentual_vencido}%</strong> do saldo em aberto</div>}
      </div>
      {d && (
        <div className="tabela">
          <table>
            <thead><tr><th>Parceiro</th><th className="num">Títulos</th>
              {FAIXAS.map(([, r]) => <th key={r} className="num">{r}</th>)}<th className="num">Total</th>
              {d.total.provisao_perdas !== undefined && <th className="num">Provisão</th>}</tr></thead>
            <tbody>
              {d.parceiros.map((p: any) => (
                <tr key={p.parceiro_id}><td>{p.parceiro}</td><td className="num">{p.titulos}</td>
                  {FAIXAS.map(([k]) => <td key={k} className="num">{Number(p[k]) ? brl(p[k]) : ''}</td>)}
                  <td className="num"><strong>{brl(p.total)}</strong></td>
                  {p.provisao_perdas !== undefined && <td className="num">{brl(p.provisao_perdas)}</td>}</tr>
              ))}
              <tr><td><strong>Total</strong></td><td />
                {FAIXAS.map(([k]) => <td key={k} className="num"><strong>{brl(d.total[k])}</strong></td>)}
                <td className="num"><strong>{brl(d.total.total)}</strong></td>
                {d.total.provisao_perdas !== undefined && <td className="num"><strong>{brl(d.total.provisao_perdas)}</strong></td>}</tr>
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

// ---- Pagamentos recorrentes (ERP-0114) ---------------------------------------------

export function Recorrentes() {
  const { filiais } = useListas()
  const [lista, setLista] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [editando, setEditando] = useState<any | null>(null)
  const [competencia, setCompetencia] = useState(hoje().slice(0, 7))
  const [gerado, setGerado] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/financeiro/recorrentes').then(setLista).catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar(); api<any[]>('/cadastros/parceiros').then(setParceiros).catch(() => undefined) }, [carregar])
  const nome = (id: number) => parceiros.find(p => p.id === id)?.nome ?? id

  return (
    <>
      <div className="topo">
        <h1>Pagamentos recorrentes</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <input type="month" value={competencia} onChange={e => setCompetencia(e.target.value)} />
          <button onClick={() => tentar(async () => setGerado(await api('/financeiro/recorrentes/gerar',
            { body: { competencia } })), setErro, carregar)}>Gerar títulos da competência</button>
          <button className="primario" onClick={() => setEditando({ filial_id: filiais[0]?.id, tipo: 'PAGAR',
            parceiro_id: parceiros[0]?.id, descricao: '', valor: 0, dia_vencimento: 10, inicio: hoje(), fim: null,
            periodicidade: 'MENSAL', regra_feriado: 'POSTERGAR', indexador: null, ativa: true })}>Nova recorrência</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {gerado && <div className="aviso">{gerado.gerados} título(s) gerado(s) para {gerado.competencia}. Gerar de novo a mesma competência não duplica.</div>}
      <div className="tabela">
        <table>
          <thead><tr><th>Descrição</th><th>Tipo</th><th>Parceiro</th><th className="num">Valor</th><th>Dia</th><th>Periodicidade</th>
            <th>Vigência</th><th>Última gerada</th><th>Ativa</th><th></th></tr></thead>
          <tbody>
            {lista.map(r => (
              <tr key={r.id}><td>{r.descricao}</td><td>{r.tipo}</td><td>{nome(r.parceiro_id)}</td>
                <td className="num">{brl(r.valor)}</td><td>{r.dia_vencimento}</td><td>{r.periodicidade}</td>
                <td>{dataBR(r.inicio)} a {r.fim ? dataBR(r.fim) : 'indeterminado'}</td>
                <td>{r.ultima_competencia ?? '—'}</td><td>{r.ativa ? 'sim' : 'não'}</td>
                <td className="acoes"><button className="pequeno" onClick={() => setEditando(r)}>Editar</button></td></tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhuma recorrência cadastrada.</div>}
      </div>
      {editando && (
        <Modal titulo={editando.id ? 'Recorrência' : 'Nova recorrência'} onFechar={() => setEditando(null)}>
          <div className="form">
            <label className="span3">Descrição<input value={editando.descricao}
              onChange={e => setEditando({ ...editando, descricao: e.target.value })} /></label>
            <label className="span1">Tipo<select value={editando.tipo} onChange={e => setEditando({ ...editando, tipo: e.target.value })}>
              <option>PAGAR</option><option>RECEBER</option></select></label>
            <label className="span2">Parceiro<select value={editando.parceiro_id}
              onChange={e => setEditando({ ...editando, parceiro_id: Number(e.target.value) })}>
              {parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
            <label className="span2">Filial<select value={editando.filial_id}
              onChange={e => setEditando({ ...editando, filial_id: Number(e.target.value) })}>
              {filiais.map(f => <option key={f.id} value={f.id}>{f.codigo} - {f.nome}</option>)}</select></label>
            <label className="span1">Valor<input type="number" step="0.01" value={editando.valor}
              onChange={e => setEditando({ ...editando, valor: Number(e.target.value) })} /></label>
            <label className="span1">Dia do vencimento<input type="number" min={1} max={31} value={editando.dia_vencimento}
              onChange={e => setEditando({ ...editando, dia_vencimento: Number(e.target.value) })} /></label>
            <label className="span1">Início<input type="date" value={editando.inicio}
              onChange={e => setEditando({ ...editando, inicio: e.target.value })} /></label>
            <label className="span1">Fim<input type="date" value={editando.fim ?? ''}
              onChange={e => setEditando({ ...editando, fim: e.target.value || null })} /></label>
            <label className="span1">Periodicidade<select value={editando.periodicidade}
              onChange={e => setEditando({ ...editando, periodicidade: e.target.value })}>
              {['MENSAL', 'BIMESTRAL', 'TRIMESTRAL', 'SEMESTRAL', 'ANUAL'].map(x => <option key={x}>{x}</option>)}</select></label>
            <label className="span1">Vencimento em feriado<select value={editando.regra_feriado}
              onChange={e => setEditando({ ...editando, regra_feriado: e.target.value })}>
              <option value="POSTERGAR">Próximo dia útil</option><option value="ANTECIPAR">Dia útil anterior</option>
              <option value="MANTER">Manter</option></select></label>
            <label className="span1">Indexador<input value={editando.indexador ?? ''}
              onChange={e => setEditando({ ...editando, indexador: e.target.value || null })} /></label>
            <label className="check"><input type="checkbox" checked={editando.ativa}
              onChange={e => setEditando({ ...editando, ativa: e.target.checked })} />Ativa</label>
          </div>
          <div className="botoes">
            <button onClick={() => setEditando(null)}>Fechar</button>
            <button className="primario" onClick={() => tentar(() => editando.id
              ? api(`/financeiro/recorrentes/${editando.id}`, { method: 'PUT', body: editando })
              : api('/financeiro/recorrentes', { body: editando }), setErro, () => { setEditando(null); carregar() })}>Salvar</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Empréstimos e financiamentos (ERP-0112) ----------------------------------------

export function Emprestimos() {
  const { contas, filiais } = useListas()
  const [lista, setLista] = useState<any[]>([])
  const [credores, setCredores] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [simulacao, setSimulacao] = useState<any | null>(null)
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/financeiro/emprestimos').then(setLista).catch(e => setErro(e.message))
  }, [])
  useEffect(() => {
    carregar(); api<any[]>('/cadastros/parceiros?eh_fornecedor=true').then(setCredores).catch(() => undefined)
  }, [carregar])

  const corpo = () => ({ ...form, valor_principal: Number(form.valor_principal), taxa_mensal: Number(form.taxa_mensal),
    parcelas: Number(form.parcelas), conta_bancaria_id: form.conta_bancaria_id || null })

  return (
    <>
      <div className="topo">
        <h1>Empréstimos e financiamentos</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button className="primario" onClick={() => { setSimulacao(null); setForm({
            filial_id: filiais[0]?.id, credor_id: credores[0]?.id, contrato: '', descricao: '', sistema: 'PRICE',
            valor_principal: 10000, taxa_mensal: 1.5, parcelas: 12, data_contratacao: hoje(), primeiro_vencimento: hoje(30),
            conta_bancaria_id: contas[0]?.id ?? null }) }}>Novo contrato</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Cada parcela vira um título a pagar com amortização e juros no histórico. O principal entra no
        extrato da conta escolhida. Cancelar só é possível sem parcela paga e estorna a entrada.</p>
      <div className="tabela">
        <table>
          <thead><tr><th>Contrato</th><th>Descrição</th><th>Sistema</th><th className="num">Principal</th>
            <th className="num">Taxa a.m.</th><th className="num">Parcelas</th><th className="num">Saldo devedor</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {lista.map(e => (
              <tr key={e.id}><td>{e.contrato}</td><td>{e.descricao}</td><td>{e.sistema}</td>
                <td className="num">{brl(e.valor_principal)}</td><td className="num">{Number(e.taxa_mensal)}%</td>
                <td className="num">{e.parcelas_pagas}/{e.parcelas}</td><td className="num">{brl(e.saldo_devedor)}</td>
                <td><Marca e={e.estado} /></td>
                <td className="acoes">
                  <button className="pequeno" onClick={() => api(`/financeiro/emprestimos/${e.id}`).then(setDetalhe)}>Parcelas</button>
                  {e.estado === 'ATIVO' && <button className="pequeno" onClick={() => {
                    const motivo = prompt('Motivo do cancelamento')
                    if (motivo) tentar(() => api(`/financeiro/emprestimos/${e.id}/cancelar`, { body: { motivo } }), setErro, carregar)
                  }}>Cancelar</button>}
                </td></tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhum contrato.</div>}
      </div>

      {form && (
        <Modal titulo="Novo empréstimo ou financiamento" onFechar={() => setForm(null)} largo>
          <div className="form">
            <label className="span1">Contrato<input value={form.contrato} onChange={e => setForm({ ...form, contrato: e.target.value })} /></label>
            <label className="span3">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
            <label className="span2">Credor<select value={form.credor_id} onChange={e => setForm({ ...form, credor_id: Number(e.target.value) })}>
              {credores.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
            <label className="span1">Filial<select value={form.filial_id} onChange={e => setForm({ ...form, filial_id: Number(e.target.value) })}>
              {filiais.map(f => <option key={f.id} value={f.id}>{f.codigo}</option>)}</select></label>
            <label className="span1">Sistema<select value={form.sistema} onChange={e => setForm({ ...form, sistema: e.target.value })}>
              <option>PRICE</option><option>SAC</option></select></label>
            <label className="span1">Principal<input type="number" step="0.01" value={form.valor_principal}
              onChange={e => setForm({ ...form, valor_principal: e.target.value })} /></label>
            <label className="span1">Taxa % a.m.<input type="number" step="0.0001" value={form.taxa_mensal}
              onChange={e => setForm({ ...form, taxa_mensal: e.target.value })} /></label>
            <label className="span1">Parcelas<input type="number" value={form.parcelas}
              onChange={e => setForm({ ...form, parcelas: e.target.value })} /></label>
            <label className="span1">1º vencimento<input type="date" value={form.primeiro_vencimento}
              onChange={e => setForm({ ...form, primeiro_vencimento: e.target.value })} /></label>
            <label className="span1">Contratação<input type="date" value={form.data_contratacao}
              onChange={e => setForm({ ...form, data_contratacao: e.target.value })} /></label>
            <label className="span1">Índice de correção<input value={form.indice_correcao ?? ''} placeholder="pré-fixado"
              onChange={e => setForm({ ...form, indice_correcao: e.target.value || null })} /></label>
            <label className="span3">Garantias<input value={form.garantias ?? ''}
              onChange={e => setForm({ ...form, garantias: e.target.value || null })} /></label>
            <label className="span3">Conta onde o principal entrou
              <select value={form.conta_bancaria_id ?? ''} onChange={e => setForm({ ...form, conta_bancaria_id: Number(e.target.value) || null })}>
                <option value="">Não lançar entrada</option>
                {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          </div>
          <div className="botoes">
            <button onClick={() => tentar(async () => setSimulacao(await api('/financeiro/emprestimos/simular', { body: corpo() })), setErro)}>Simular</button>
            <button className="primario" onClick={() => tentar(() => api('/financeiro/emprestimos', { body: corpo() }),
              setErro, () => { setForm(null); carregar() })}>Contratar</button>
          </div>
          {simulacao && (
            <>
              <p className="muted">Juros totais {brl(simulacao.total_juros)} · total pago {brl(simulacao.total_pago)}</p>
              <TabelaParcelas linhas={simulacao.parcelas} />
            </>
          )}
        </Modal>
      )}
      {detalhe && (
        <Modal titulo={`Contrato ${detalhe.emprestimo.contrato}`} onFechar={() => setDetalhe(null)} largo>
          <div className="tabela">
            <table>
              <thead><tr><th>Parcela</th><th>Vencimento</th><th className="num">Valor</th><th className="num">Saldo</th><th>Status</th><th>Composição</th></tr></thead>
              <tbody>
                {detalhe.parcelas.map((p: any) => (
                  <tr key={p.titulo_id}><td>{p.parcela}</td><td>{dataBR(p.vencimento)}</td><td className="num">{brl(p.valor)}</td>
                    <td className="num">{brl(p.saldo)}</td><td><span className={`status ${p.status}`}>{p.status}</span></td>
                    <td className="muted">{p.historico}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </Modal>
      )}
    </>
  )
}

function TabelaParcelas({ linhas }: { linhas: any[] }) {
  return (
    <div className="tabela">
      <table>
        <thead><tr><th>#</th><th>Vencimento</th><th className="num">Amortização</th><th className="num">Juros</th>
          <th className="num">Parcela</th><th className="num">Saldo devedor</th></tr></thead>
        <tbody>
          {linhas.map(l => (
            <tr key={l.parcela}><td>{l.parcela}</td><td>{dataBR(l.vencimento)}</td><td className="num">{brl(l.amortizacao)}</td>
              <td className="num">{brl(l.juros)}</td><td className="num">{brl(l.valor)}</td><td className="num">{brl(l.saldo_devedor)}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ---- Prestação de contas (ERP-0113) -------------------------------------------------

const CATEGORIAS = ['TRANSPORTE', 'HOSPEDAGEM', 'ALIMENTACAO', 'COMBUSTIVEL', 'MATERIAL', 'OUTROS']

export function PrestacaoContas() {
  const { contas } = useListas()
  const [lista, setLista] = useState<any[]>([])
  const [adiantamentos, setAdiantamentos] = useState<any[]>([])
  const [aberta, setAberta] = useState<any | null>(null)
  const [item, setItem] = useState<any>({ data: hoje(), descricao: '', categoria: 'OUTROS', valor: '', comprovante: '' })
  const [novo, setNovo] = useState<number | null>(null)
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<any[]>('/financeiro/prestacoes').then(setLista).catch(e => setErro(e.message))
    api<any[]>('/financeiro/titulos?tipo=PAGAR').then(ts => setAdiantamentos(ts.filter((t: any) => t.adiantamento
      && t.valor_baixado > 0))).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const recarregarAberta = (id: number) => api(`/financeiro/prestacoes/${id}`).then(setAberta)
  const acao = (caminho: string, body: any = {}) => tentar(() => api(`/financeiro/prestacoes/${aberta.id}/${caminho}`,
    { body }), setErro, () => { recarregarAberta(aberta.id); carregar() })

  return (
    <>
      <div className="topo">
        <h1>Prestação de contas</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <select value={novo ?? ''} onChange={e => setNovo(Number(e.target.value) || null)}>
            <option value="">Adiantamento pago…</option>
            {adiantamentos.map(t => <option key={t.id} value={t.id}>{t.parceiro_nome} · {t.prefixo}{t.numero} · {brl(t.valor_baixado)}</option>)}
          </select>
          <button className="primario" disabled={!novo} onClick={() => tentar(async () => {
            const p = await api<any>('/financeiro/prestacoes', { body: { adiantamento_id: novo } }); setAberta(p)
          }, setErro, carregar)}>Abrir prestação</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Quem presta contas não aprova a própria. Na aprovação as despesas viram um título compensado
        com o adiantamento; sobra fica a devolver, gasto maior fica como reembolso em aberto.</p>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Adiantamento</th><th className="num">Adiantado</th><th className="num">Gasto</th>
            <th className="num">A devolver</th><th className="num">A reembolsar</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {lista.map(p => (
              <tr key={p.id}><td>{p.id}</td><td>{p.adiantamento_id}</td><td className="num">{brl(p.valor_adiantado)}</td>
                <td className="num">{brl(p.valor_gasto)}</td><td className="num">{brl(p.saldo_devolver)}</td>
                <td className="num">{brl(p.saldo_reembolsar)}</td><td><Marca e={p.estado} /></td>
                <td className="acoes"><button className="pequeno" onClick={() => setAberta(p)}>Abrir</button></td></tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhuma prestação de contas.</div>}
      </div>

      {aberta && (
        <Modal titulo={`Prestação ${aberta.id}`} onFechar={() => setAberta(null)} largo>
          <p><Marca e={aberta.estado} /> Adiantado {brl(aberta.valor_adiantado)} · gasto {brl(aberta.valor_gasto)}
            {aberta.motivo_reprovacao && <span className="erro"> Reprovada: {aberta.motivo_reprovacao}</span>}</p>
          <div className="tabela">
            <table>
              <thead><tr><th>Data</th><th>Descrição</th><th>Categoria</th><th>Comprovante</th><th className="num">Valor</th><th></th></tr></thead>
              <tbody>
                {aberta.itens.map((i: any) => (
                  <tr key={i.id}><td>{dataBR(i.data)}</td><td>{i.descricao}</td><td>{i.categoria}</td><td>{i.comprovante}</td>
                    <td className="num">{brl(i.valor)}</td>
                    <td className="acoes">{['ABERTA', 'REPROVADA'].includes(aberta.estado) && <button className="pequeno"
                      onClick={() => tentar(() => api(`/financeiro/prestacoes/${aberta.id}/itens/${i.id}`, { method: 'DELETE' }),
                        setErro, () => recarregarAberta(aberta.id))}>Remover</button>}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          {['ABERTA', 'REPROVADA'].includes(aberta.estado) && (
            <div className="form">
              <label className="span1">Data<input type="date" value={item.data} onChange={e => setItem({ ...item, data: e.target.value })} /></label>
              <label className="span2">Descrição<input value={item.descricao} onChange={e => setItem({ ...item, descricao: e.target.value })} /></label>
              <label className="span1">Categoria<select value={item.categoria} onChange={e => setItem({ ...item, categoria: e.target.value })}>
                {CATEGORIAS.map(c => <option key={c}>{c}</option>)}</select></label>
              <label className="span1">Valor<input type="number" step="0.01" value={item.valor} onChange={e => setItem({ ...item, valor: e.target.value })} /></label>
              <label className="span2">Comprovante (nº/chave)<input value={item.comprovante} onChange={e => setItem({ ...item, comprovante: e.target.value })} /></label>
              <div className="span1"><button onClick={() => acao('itens', { ...item, valor: Number(item.valor) })}>Incluir despesa</button></div>
            </div>
          )}
          <div className="botoes">
            {['ABERTA', 'REPROVADA'].includes(aberta.estado) && <button className="primario" onClick={() => acao('enviar')}>Enviar para aprovação</button>}
            {aberta.estado === 'ENVIADA' && <>
              <button onClick={() => { const motivo = prompt('Motivo da reprovação'); if (motivo) acao('reprovar', { motivo }) }}>Reprovar</button>
              <button className="primario" onClick={() => acao('aprovar', { data: hoje() })}>Aprovar</button>
            </>}
            {aberta.estado === 'APROVADA' && aberta.saldo_devolver > 0 && (
              <button className="primario" onClick={() => acao('devolucao', { conta_bancaria_id: contas[0]?.id, data: hoje() })}>
                Registrar devolução de {brl(aberta.saldo_devolver)}</button>
            )}
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Painel financeiro (ERP-0092) ---------------------------------------------------

export function PainelFinanceiro() {
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api('/financeiro/painel').then(setD).catch(e => setErro(e.message)) }, [])
  if (!d) return <>{erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>}</>
  const Kpi = ({ r, v, alerta }: { r: string; v: number; alerta?: boolean }) => (
    <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{brl(v)}</div></div>
  )
  return (
    <>
      <div className="topo"><h1>Painel financeiro</h1><span className="muted">{dataBR(d.data)}</span></div>
      <div className="cards">
        <Kpi r="Saldo disponível" v={d.saldo_disponivel} />
        <Kpi r="Posição em 7 dias" v={d.posicao_7_dias} alerta={d.posicao_7_dias < 0} />
        <div className="card kpi"><div className="rotulo">Inadimplência</div><div className="valor">{d.inadimplencia_percentual}%</div></div>
        <Kpi r="Programado (7 dias)" v={d.pagar.programado_7_dias} />
      </div>
      <h2>A receber</h2>
      <div className="cards">
        <Kpi r="Em aberto" v={d.receber.total} /><Kpi r="Vencido" v={d.receber.vencido} alerta={d.receber.vencido > 0} />
        <Kpi r="Vence hoje" v={d.receber.hoje} /><Kpi r="Próximos 7 dias" v={d.receber.proximos_7_dias} />
        <Kpi r="Recebido no mês" v={d.receber.recebido_no_mes} />
      </div>
      <h2>A pagar</h2>
      <div className="cards">
        <Kpi r="Em aberto" v={d.pagar.total} /><Kpi r="Vencido" v={d.pagar.vencido} alerta={d.pagar.vencido > 0} />
        <Kpi r="Vence hoje" v={d.pagar.hoje} /><Kpi r="Próximos 7 dias" v={d.pagar.proximos_7_dias} />
        <Kpi r="Pago no mês" v={d.pagar.pago_no_mes} />
      </div>
      <h2>Contas e caixas</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Conta</th><th>Tipo</th><th className="num">Saldo</th></tr></thead>
          <tbody>{d.contas.map((c: any) => <tr key={c.id}><td>{c.descricao}</td><td>{c.tipo}</td><td className="num">{brl(c.saldo)}</td></tr>)}</tbody>
        </table>
      </div>
    </>
  )
}

// ---- Seleção de títulos por parceiro (usada em encontro, alocação e renegociação) -----------

function useTitulosDoParceiro(parceiroId: number | null, tipo?: string) {
  const [titulos, setTitulos] = useState<any[]>([])
  useEffect(() => {
    if (!parceiroId) { setTitulos([]); return }
    const qs = new URLSearchParams({ parceiro_id: String(parceiroId), status: 'PENDENTE' })
    if (tipo) qs.set('tipo', tipo)
    api<any[]>(`/financeiro/titulos?${qs}`).then(ts => setTitulos(ts.filter(t => !t.adiantamento))).catch(() => undefined)
  }, [parceiroId, tipo])
  return [titulos, setTitulos] as const
}

function TabelaSelecao({ titulos, marcados, alternar }: { titulos: any[]; marcados: number[]; alternar: (id: number) => void }) {
  return (
    <div className="tabela">
      <table>
        <thead><tr><th></th><th>Documento</th><th>Tipo</th><th>Vencimento</th><th className="num">Saldo</th></tr></thead>
        <tbody>
          {titulos.map(t => (
            <tr key={t.id}>
              <td><input type="checkbox" checked={marcados.includes(t.id)} onChange={() => alternar(t.id)} /></td>
              <td>{t.prefixo}{t.numero}/{t.parcela}</td><td>{t.tipo}</td><td>{dataBR(t.vencimento)}</td>
              <td className="num">{brl(t.saldo)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {titulos.length === 0 && <div className="vazio">Nenhum título pendente.</div>}
    </div>
  )
}

function useParceiros(filtro = '') {
  const [parceiros, setParceiros] = useState<any[]>([])
  useEffect(() => { api<any[]>(`/cadastros/parceiros${filtro}`).then(setParceiros).catch(() => undefined) }, [filtro])
  return parceiros
}

// ---- Encontro de contas (ERP-0103) ----------------------------------------------------

export function EncontroContas() {
  const [sugeridos, setSugeridos] = useState<any[]>([])
  const [historico, setHistorico] = useState<any[]>([])
  const [parceiro, setParceiro] = useState<number | null>(null)
  const [titulos] = useTitulosDoParceiro(parceiro)
  const [receber, setReceber] = useState<number | null>(null)
  const [pagar, setPagar] = useState<number | null>(null)
  const [valor, setValor] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/financeiro/encontros/sugeridos').then(setSugeridos).catch(e => setErro(e.message))
    api<any[]>('/financeiro/encontros').then(setHistorico).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const doc = (t: any) => `${t.prefixo}${t.numero}/${t.parcela} · venc. ${dataBR(t.vencimento)} · ${brl(t.saldo)}`

  return (
    <>
      <div className="topo"><h1>Encontro de contas</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Compensa o que o parceiro deve com o que a empresa deve a ele, sem passar pelo caixa. As duas
        baixas só se estornam juntas.</p>
      <h2>Parceiros com saldo nos dois lados</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Parceiro</th><th className="num">A receber</th><th className="num">A pagar</th><th className="num">Compensável</th><th></th></tr></thead>
          <tbody>
            {sugeridos.map(s => (
              <tr key={s.parceiro_id}><td>{s.parceiro}</td><td className="num">{brl(s.a_receber)}</td>
                <td className="num">{brl(s.a_pagar)}</td><td className="num">{brl(s.compensavel)}</td>
                <td className="acoes"><button className="pequeno" onClick={() => { setParceiro(s.parceiro_id); setReceber(null); setPagar(null) }}>Compensar</button></td></tr>
            ))}
          </tbody>
        </table>
        {sugeridos.length === 0 && <div className="vazio">Nenhum parceiro com saldo a receber e a pagar ao mesmo tempo.</div>}
      </div>
      {parceiro && (
        <div className="card" style={{ marginTop: 12 }}>
          <div className="form">
            <label className="span2">A receber
              <select value={receber ?? ''} onChange={e => setReceber(Number(e.target.value) || null)}>
                <option value="">Escolha…</option>
                {titulos.filter(t => t.tipo === 'RECEBER').map(t => <option key={t.id} value={t.id}>{doc(t)}</option>)}
              </select></label>
            <label className="span2">A pagar
              <select value={pagar ?? ''} onChange={e => setPagar(Number(e.target.value) || null)}>
                <option value="">Escolha…</option>
                {titulos.filter(t => t.tipo === 'PAGAR').map(t => <option key={t.id} value={t.id}>{doc(t)}</option>)}
              </select></label>
            <label className="span1">Valor (vazio = menor saldo)<input type="number" step="0.01" value={valor} onChange={e => setValor(e.target.value)} /></label>
          </div>
          <div className="botoes">
            <button className="primario" disabled={!receber || !pagar} onClick={() => tentar(() => api('/financeiro/encontros', {
              body: { receber_id: receber, pagar_id: pagar, valor: valor ? Number(valor) : null } }), setErro,
              () => { setParceiro(null); setValor(''); carregar() })}>Compensar</button>
          </div>
        </div>
      )}
      <h2 style={{ marginTop: 20 }}>Encontros realizados</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Data</th><th>Títulos</th><th className="num">Valor</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {historico.map(h => (
              <tr key={h.id}><td>{h.id}</td><td>{dataBR(h.data)}</td><td>receber {h.receber_id} × pagar {h.pagar_id}</td>
                <td className="num">{brl(h.valor)}</td><td><Marca e={h.estado} /></td>
                <td className="acoes">{h.estado === 'ATIVO' && <button className="pequeno" onClick={() => {
                  const motivo = prompt('Motivo do estorno'); if (motivo) tentar(() => api(`/financeiro/encontros/${h.id}/estornar`, { body: { motivo } }), setErro, carregar)
                }}>Estornar</button>}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

// ---- Recebimento/pagamento alocado em vários títulos (ERP-0098) ----------------------------

export function AlocacaoBaixa() {
  const { contas } = useListas()
  const parceiros = useParceiros()
  const [tipo, setTipo] = useState('RECEBER')
  const [parceiro, setParceiro] = useState<number | null>(null)
  const [titulos] = useTitulosDoParceiro(parceiro, tipo)
  const [marcados, setMarcados] = useState<number[]>([])
  const [valor, setValor] = useState('')
  const [conta, setConta] = useState<number | null>(null)
  const [documento, setDocumento] = useState('')
  const [sim, setSim] = useState<any | null>(null)
  const [ok, setOk] = useState('')
  const [erro, setErro] = useState('')
  const alternar = (id: number) => setMarcados(m => m.includes(id) ? m.filter(x => x !== id) : [...m, id])
  const corpo = () => ({ titulos: marcados, valor: Number(valor), data: hoje(), conta_bancaria_id: conta ?? contas[0]?.id,
    numero_documento: documento || null })

  return (
    <>
      <div className="topo"><h1>Baixa com alocação</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="aviso">{ok}</div>}
      <p className="muted">Um valor recebido (ou pago) distribuído entre vários títulos do mesmo parceiro: o mais antigo
        primeiro, com juros e multa do atraso. Entra um único lançamento no extrato.</p>
      <div className="filtros">
        <label className="campo">Carteira<select value={tipo} onChange={e => { setTipo(e.target.value); setMarcados([]) }}>
          <option value="RECEBER">A receber</option><option value="PAGAR">A pagar</option></select></label>
        <label className="campo">Parceiro<select value={parceiro ?? ''} onChange={e => { setParceiro(Number(e.target.value) || null); setMarcados([]); setSim(null) }}>
          <option value="">Escolha…</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label className="campo">Valor<input type="number" step="0.01" value={valor} onChange={e => setValor(e.target.value)} /></label>
        <label className="campo">Conta<select value={conta ?? contas[0]?.id ?? ''} onChange={e => setConta(Number(e.target.value))}>
          {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label className="campo">Documento<input value={documento} onChange={e => setDocumento(e.target.value)} /></label>
      </div>
      <TabelaSelecao titulos={titulos} marcados={marcados} alternar={alternar} />
      <div className="botoes">
        <button disabled={!marcados.length || !valor} onClick={() => tentar(async () => setSim(await api('/financeiro/alocacoes/simular', { body: corpo() })), setErro)}>Simular alocação</button>
        <button className="primario" disabled={!sim} onClick={() => tentar(async () => {
          const r = await api<any>('/financeiro/alocacoes', { body: corpo() })
          setOk(`Lote ${r.lote_id}: ${brl(r.valor_total)} baixados em ${r.itens.length} título(s).`); setSim(null); setMarcados([])
        }, setErro)}>Confirmar baixa</button>
      </div>
      {sim && (
        <div className="tabela">
          <table>
            <thead><tr><th>Documento</th><th>Vencimento</th><th className="num">Saldo</th><th className="num">Principal</th>
              <th className="num">Juros</th><th className="num">Multa</th><th className="num">Desconto</th><th className="num">Total</th></tr></thead>
            <tbody>
              {sim.itens.map((i: any) => (
                <tr key={i.titulo_id}><td>{i.documento}</td><td>{dataBR(i.vencimento)}</td><td className="num">{brl(i.saldo)}</td>
                  <td className="num">{brl(i.valor)}</td><td className="num">{brl(i.juros)}</td><td className="num">{brl(i.multa)}</td>
                  <td className="num">{brl(i.desconto)}</td><td className="num">{brl(i.total)}</td></tr>
              ))}
            </tbody>
          </table>
          {sim.sobra > 0 && <div className="aviso">Sobram {brl(sim.sobra)} sem título. Registre a sobra como adiantamento ou reduza o valor.</div>}
        </div>
      )}
    </>
  )
}

// ---- Adiantamentos (ERP-0102) -------------------------------------------------------------

export function Adiantamentos() {
  const { contas } = useListas()
  const [tipo, setTipo] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [devolver, setDevolver] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`/financeiro/adiantamentos${tipo ? `?tipo=${tipo}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [tipo])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Adiantamentos não alocados</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Valor pago ou recebido antecipadamente que ainda não foi compensado com um título. A devolução
        reduz o saldo não alocado e lança a entrada ou saída no extrato.</p>
      <div className="filtros"><label className="campo">Carteira<select value={tipo} onChange={e => setTipo(e.target.value)}>
        <option value="">Todas</option><option value="PAGAR">A fornecedores</option><option value="RECEBER">De clientes</option></select></label></div>
      <div className="tabela">
        <table>
          <thead><tr><th>Parceiro</th><th>Documento</th><th>Tipo</th><th>Emissão</th><th className="num">Pago</th><th className="num">Não alocado</th><th></th></tr></thead>
          <tbody>
            {lista.map(a => (
              <tr key={a.titulo_id}><td>{a.parceiro}</td><td>{a.documento}</td><td>{a.tipo}</td><td>{dataBR(a.emissao)}</td>
                <td className="num">{brl(a.pago)}</td><td className="num"><strong>{brl(a.nao_alocado)}</strong></td>
                <td className="acoes"><button className="pequeno" onClick={() => setDevolver({ ...a, valor: a.nao_alocado, conta_bancaria_id: contas[0]?.id })}>Devolução</button></td></tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhum adiantamento com saldo não alocado.</div>}
      </div>
      {devolver && (
        <Modal titulo={`Devolução — ${devolver.parceiro}`} onFechar={() => setDevolver(null)} estreito>
          <div className="form">
            <label className="span2">Valor<input type="number" step="0.01" value={devolver.valor} onChange={e => setDevolver({ ...devolver, valor: e.target.value })} /></label>
            <label className="span2">Conta<select value={devolver.conta_bancaria_id} onChange={e => setDevolver({ ...devolver, conta_bancaria_id: Number(e.target.value) })}>
              {contas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          </div>
          <div className="botoes">
            <button onClick={() => setDevolver(null)}>Fechar</button>
            <button className="primario" onClick={() => tentar(() => api(`/financeiro/adiantamentos/${devolver.titulo_id}/devolucao`, {
              body: { valor: Number(devolver.valor), conta_bancaria_id: devolver.conta_bancaria_id, data: hoje() } }),
            setErro, () => { setDevolver(null); carregar() })}>Registrar devolução</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- Renegociação com simulação (ERP-0104) ----------------------------------------------

export function Renegociacao() {
  const parceiros = useParceiros()
  const [tipo, setTipo] = useState('RECEBER')
  const [parceiro, setParceiro] = useState<number | null>(null)
  const [titulos] = useTitulosDoParceiro(parceiro, tipo)
  const [marcados, setMarcados] = useState<number[]>([])
  const [params, setParams] = useState<any>({ juros_mes: 1, desconto: 0, parcelas: 3, primeiro_vencimento: hoje(30), cobrar_encargos: true })
  const [sim, setSim] = useState<any | null>(null)
  const [ok, setOk] = useState('')
  const [erro, setErro] = useState('')
  const alternar = (id: number) => { setSim(null); setMarcados(m => m.includes(id) ? m.filter(x => x !== id) : [...m, id]) }
  return (
    <>
      <div className="topo"><h1>Renegociação de títulos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="aviso">{ok}</div>}
      <p className="muted">Simule antes de gravar: saldo, encargos do atraso, desconto e juros do parcelamento. O acordo
        baixa os títulos originais e cria as novas parcelas.</p>
      <div className="filtros">
        <label className="campo">Carteira<select value={tipo} onChange={e => { setTipo(e.target.value); setMarcados([]) }}>
          <option value="RECEBER">A receber</option><option value="PAGAR">A pagar</option></select></label>
        <label className="campo">Parceiro<select value={parceiro ?? ''} onChange={e => { setParceiro(Number(e.target.value) || null); setMarcados([]); setSim(null) }}>
          <option value="">Escolha…</option>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label className="campo">Juros % a.m.<input type="number" step="0.01" value={params.juros_mes} onChange={e => setParams({ ...params, juros_mes: e.target.value })} /></label>
        <label className="campo">Desconto<input type="number" step="0.01" value={params.desconto} onChange={e => setParams({ ...params, desconto: e.target.value })} /></label>
        <label className="campo">Parcelas<input type="number" min={1} value={params.parcelas} onChange={e => setParams({ ...params, parcelas: e.target.value })} /></label>
        <label className="campo">1º vencimento<input type="date" value={params.primeiro_vencimento} onChange={e => setParams({ ...params, primeiro_vencimento: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={params.cobrar_encargos} onChange={e => setParams({ ...params, cobrar_encargos: e.target.checked })} />Cobrar encargos do atraso</label>
      </div>
      <TabelaSelecao titulos={titulos} marcados={marcados} alternar={alternar} />
      <div className="botoes">
        <button disabled={!marcados.length} onClick={() => tentar(async () => setSim(await api('/financeiro/renegociacoes/simular', {
          body: { ...params, titulos: marcados, juros_mes: Number(params.juros_mes), desconto: Number(params.desconto), parcelas: Number(params.parcelas) } })), setErro)}>Simular</button>
        <button className="primario" disabled={!sim} onClick={() => tentar(async () => {
          const r = await api<any>('/financeiro/acordos', { body: sim.acordo_in })
          setOk(`Acordo ${r.id} gravado: ${brl(r.valor_total)}.`); setSim(null); setMarcados([])
        }, setErro)}>Gravar acordo</button>
        <button disabled={!sim} onClick={() => {
          const justificativa = prompt('Justificativa para o aprovador')
          if (justificativa) tentar(async () => {
            const r = await api<any>('/financeiro/aprovacoes', { body: { tipo: 'ACORDO', justificativa, dados: sim.acordo_in } })
            setOk(`Solicitação ${r.id} enviada para aprovação.`); setSim(null); setMarcados([])
          }, setErro)
        }}>Enviar para aprovação</button>
      </div>
      {sim && (
        <>
          <div className="cards">
            <div className="card kpi"><div className="rotulo">Saldo original</div><div className="valor">{brl(sim.saldo_original)}</div></div>
            <div className="card kpi"><div className="rotulo">Encargos do atraso</div><div className="valor">{brl(sim.encargos_atraso)}</div></div>
            <div className="card kpi"><div className="rotulo">Juros do parcelamento</div><div className="valor">{brl(sim.juros_parcelamento)}</div></div>
            <div className="card kpi"><div className="rotulo">Total do acordo</div><div className="valor">{brl(sim.total)}</div></div>
          </div>
          <div className="tabela">
            <table><thead><tr><th>Parcela</th><th>Vencimento</th><th className="num">Valor</th></tr></thead>
              <tbody>{sim.parcelas.map((p: any) => <tr key={p.parcela}><td>{p.parcela}</td><td>{dataBR(p.vencimento)}</td><td className="num">{brl(p.valor)}</td></tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </>
  )
}

// ---- Caixa: suprimento, sangria e fechamento (ERP-0109) -------------------------------------

export function Caixa() {
  const { contas } = useListas()
  const caixas = contas.filter(c => c.tipo === 'CAIXA')
  const [caixa, setCaixa] = useState<number | null>(null)
  const [data, setData] = useState(hoje())
  const [op, setOp] = useState<any>({ operacao: 'SUPRIMENTO', valor: '', conta_id: null, historico: '' })
  const [fechamento, setFechamento] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const atual = caixa ?? caixas[0]?.id
  const carregar = useCallback(() => {
    if (atual) api<any[]>(`/financeiro/caixa/${atual}/fechamento?data=${data}`).then(setFechamento).catch(e => setErro(e.message))
  }, [atual, data])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Caixa e tesouraria</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label className="campo">Caixa<select value={atual ?? ''} onChange={e => setCaixa(Number(e.target.value))}>
          {caixas.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label className="campo">Data<input type="date" value={data} onChange={e => setData(e.target.value)} /></label>
      </div>
      <div className="card">
        <div className="form">
          <label className="span1">Operação<select value={op.operacao} onChange={e => setOp({ ...op, operacao: e.target.value })}>
            <option value="SUPRIMENTO">Suprimento</option><option value="SANGRIA">Sangria</option></select></label>
          <label className="span1">{op.operacao === 'SUPRIMENTO' ? 'Vem de' : 'Vai para'}<select value={op.conta_id ?? ''} onChange={e => setOp({ ...op, conta_id: Number(e.target.value) })}>
            <option value="">Escolha…</option>{contas.filter(c => c.id !== atual).map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="span1">Valor<input type="number" step="0.01" value={op.valor} onChange={e => setOp({ ...op, valor: e.target.value })} /></label>
          <label className="span1">Histórico<input value={op.historico} onChange={e => setOp({ ...op, historico: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" disabled={!op.conta_id || !op.valor} onClick={() => tentar(() => api('/financeiro/caixa/operacoes', {
          body: { ...op, caixa_id: atual, valor: Number(op.valor), data, historico: op.historico || null } }), setErro,
          () => { setOp({ ...op, valor: '', historico: '' }); carregar() })}>Registrar</button></div>
      </div>
      <h2 style={{ marginTop: 16 }}>Fechamento por operador</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Operador</th><th className="num">Entradas</th><th className="num">Saídas</th><th className="num">Suprimentos</th>
            <th className="num">Sangrias</th><th className="num">Resultado</th><th className="num">Lançamentos</th></tr></thead>
          <tbody>
            {fechamento.map(f => (
              <tr key={f.usuario_id ?? 0}><td>{f.operador}</td><td className="num">{brl(f.entradas)}</td><td className="num">{brl(f.saidas)}</td>
                <td className="num">{brl(f.suprimentos)}</td><td className="num">{brl(f.sangrias)}</td>
                <td className="num"><strong>{brl(f.saldo_operacao)}</strong></td><td className="num">{f.lancamentos}</td></tr>
            ))}
          </tbody>
        </table>
        {fechamento.length === 0 && <div className="vazio">Nenhum lançamento no caixa nesta data.</div>}
      </div>
    </>
  )
}

// ---- Aprovações financeiras (estorno, acordo, baixa em lote) ----------------------------

export function AprovacoesFinanceiras() {
  const [estado, setEstado] = useState('PENDENTE')
  const [lista, setLista] = useState<any[]>([])
  const [estorno, setEstorno] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`/financeiro/aprovacoes${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message))
  }, [estado])
  useEffect(carregar, [carregar])
  const acao = (id: number, caminho: string, body?: any) =>
    tentar(() => api(`/financeiro/aprovacoes/${id}/${caminho}`, { method: 'POST', body }), setErro, carregar)
  return (
    <>
      <div className="topo">
        <h1>Aprovações financeiras</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button className="primario" onClick={() => setEstorno({ baixa_id: '', data: hoje(), motivo: '', justificativa: '' })}>Pedir estorno de baixa</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Estornos, renegociações e baixas em lote podem exigir aprovação (Parâmetros do financeiro).
        Com processo de workflow FIN_ESTORNO, FIN_ACORDO ou FIN_BAIXA_LOTE ativo, valem as alçadas; sem ele, outro usuário
        com permissão aprova. Quem pede nunca aprova o próprio pedido.</p>
      <div className="filtros"><label className="campo">Situação<select value={estado} onChange={e => setEstado(e.target.value)}>
        <option value="">Todas</option>{['PENDENTE', 'EXECUTADA', 'REPROVADA', 'CANCELADA'].map(x => <option key={x}>{x}</option>)}</select></label></div>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Tipo</th><th>Descrição</th><th className="num">Valor</th><th>Justificativa</th><th>Situação</th><th>Resultado</th><th></th></tr></thead>
          <tbody>
            {lista.map(s => (
              <tr key={s.id}><td>{s.id}</td><td>{s.tipo}</td><td>{s.descricao}</td><td className="num">{brl(s.valor)}</td>
                <td>{s.justificativa}</td><td><span className={`status ${s.estado === 'EXECUTADA' ? 'BAIXADO' : s.estado === 'PENDENTE' ? 'EM_APROVACAO' : 'CANCELADO'}`}>{s.estado}</span></td>
                <td className="muted">{s.resultado ?? s.motivo_decisao ?? ''}</td>
                <td className="acoes">{s.estado === 'PENDENTE' && <>
                  <button className="pequeno" onClick={() => acao(s.id, 'executar')}>Aprovar e executar</button>
                  <button className="pequeno" onClick={() => { const motivo = prompt('Motivo da reprovação'); if (motivo) acao(s.id, 'reprovar', { motivo }) }}>Reprovar</button>
                  <button className="pequeno" onClick={() => acao(s.id, 'cancelar')}>Cancelar</button>
                </>}</td></tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhuma solicitação.</div>}
      </div>
      {estorno && (
        <Modal titulo="Pedir estorno de baixa" onFechar={() => setEstorno(null)} estreito>
          <div className="form">
            <label className="span2">Nº da baixa<input type="number" value={estorno.baixa_id} onChange={e => setEstorno({ ...estorno, baixa_id: e.target.value })} /></label>
            <label className="span2">Data do estorno<input type="date" value={estorno.data} onChange={e => setEstorno({ ...estorno, data: e.target.value })} /></label>
            <label className="span4">Motivo<input value={estorno.motivo} onChange={e => setEstorno({ ...estorno, motivo: e.target.value })} /></label>
            <label className="span4">Justificativa para o aprovador<input value={estorno.justificativa} onChange={e => setEstorno({ ...estorno, justificativa: e.target.value })} /></label>
          </div>
          <div className="botoes">
            <button onClick={() => setEstorno(null)}>Fechar</button>
            <button className="primario" onClick={() => tentar(() => api('/financeiro/aprovacoes', { body: {
              tipo: 'ESTORNO', justificativa: estorno.justificativa,
              dados: { baixa_id: Number(estorno.baixa_id), data: estorno.data, motivo: estorno.motivo } } }), setErro,
            () => { setEstorno(null); carregar() })}>Enviar para aprovação</button>
          </div>
        </Modal>
      )}
    </>
  )
}
