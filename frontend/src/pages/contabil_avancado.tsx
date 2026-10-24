import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useDado<T = any>(caminho: string | null) {
  const [dado, setDado] = useState<T | null>(null)
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => { if (caminho) api<T>(caminho).then(setDado).catch(e => setErro(e.message)) }, [caminho])
  useEffect(recarregar, [recarregar])
  return { dado, recarregar, erro }
}
const useContas = () => useDado<any[]>('/contabil/contas?analiticas=true').dado ?? []
const ContaSel = ({ contas, valor, onChange, vazio = '' }: { contas: any[]; valor: any; onChange: (v: string) => void; vazio?: string }) =>
  <select value={valor ?? ''} onChange={e => onChange(e.target.value)}><option value="">{vazio}</option>{contas.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select>
const Est = ({ e }: { e: string }) => <span className={`status ${['CONCLUIDO', 'CONCILIADO'].includes(e) ? 'FATURADO' : ['CANCELADO', 'DIVERGENTE'].includes(e) ? 'CANCELADO' : 'ABERTO'}`}>{e}</span>

// ---- dimensões livres -----------------------------------------------------------------------------

export function Dimensoes() {
  const lista = useDado<any[]>('/contabil/dimensoes')
  const [erro, setErro] = useState('')
  const [edit, setEdit] = useState<any | null>(null)
  const [valor, setValor] = useState<any | null>(null)
  const [saldos, setSaldos] = useState<{ dim: any; inicio: string; fim: string; conta: string; dado: any | null } | null>(null)
  const verSaldos = (s: NonNullable<typeof saldos>) => tentar(async () => setSaldos({ ...s, dado: await api(`/contabil/dimensoes/${s.dim.id}/saldos?inicio=${s.inicio}&fim=${s.fim}${s.conta ? `&conta=${s.conta}` : ''}`) }), setErro)
  return (
    <>
      <div className="topo"><h1>Dimensões de análise</h1><button className="primario" onClick={() => setEdit({ codigo: '', descricao: '', obrigatoria_em: '', ativa: true })}>Nova dimensão</button></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
      <p className="muted">Eixos além do centro de custo (projeto, unidade de negócio, canal, contrato). Cada partida do lançamento pode levar um valor por dimensão;
        a dimensão fica obrigatória nas contas cujo código começa pelos prefixos informados.</p>
      {(lista.dado ?? []).map(d => <div key={d.id} className="card">
        <div className="topo"><h3>{d.codigo} — {d.descricao} {!d.ativa && <span className="muted">(inativa)</span>}</h3>
          <div className="botoes" style={{ marginTop: 0 }}>
            <button onClick={() => setValor({ dimensao: d, codigo: '', descricao: '', ativo: true })}>Novo valor</button>
            <button onClick={() => verSaldos({ dim: d, inicio: hoje().slice(0, 8) + '01', fim: hoje(), conta: '', dado: null })}>Saldos</button>
            <button onClick={() => setEdit(d)}>Editar</button></div></div>
        <p className="muted">Obrigatória em: {d.obrigatoria_em || 'nenhuma conta'}</p>
        <div>{d.valores.map((v: any) => <span key={v.id} className={`status ${v.ativo ? 'ABERTO' : 'CANCELADO'}`} style={{ marginRight: 6, cursor: 'pointer' }}
          onClick={() => setValor({ dimensao: d, ...v })}>{v.codigo} {v.descricao}</span>)}</div>
      </div>)}
      {lista.dado?.length === 0 && <div className="vazio">Nenhuma dimensão cadastrada.</div>}
      {edit && <Modal titulo={edit.id ? 'Editar dimensão' : 'Nova dimensão'} onFechar={() => setEdit(null)} estreito><div className="form">
        <label>Código<input value={edit.codigo} disabled={!!edit.id} onChange={e => setEdit({ ...edit, codigo: e.target.value })} /></label>
        <label className="span3">Descrição<input value={edit.descricao} onChange={e => setEdit({ ...edit, descricao: e.target.value })} /></label>
        <label className="span4">Obrigatória nas contas (prefixos separados por vírgula)<input value={edit.obrigatoria_em} placeholder="ex.: 6.1, 6.2" onChange={e => setEdit({ ...edit, obrigatoria_em: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={edit.ativa} onChange={e => setEdit({ ...edit, ativa: e.target.checked })} /> Ativa</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => edit.id ? api(`/contabil/dimensoes/${edit.id}`, { method: 'PUT', body: edit }) : api('/contabil/dimensoes', { body: edit }), setErro, () => { setEdit(null); lista.recarregar() })}>Salvar</button></div></div></Modal>}
      {valor && <Modal titulo={`${valor.dimensao.descricao}: ${valor.id ? 'editar valor' : 'novo valor'}`} onFechar={() => setValor(null)} estreito><div className="form">
        <label>Código<input value={valor.codigo} disabled={!!valor.id} onChange={e => setValor({ ...valor, codigo: e.target.value })} /></label>
        <label className="span3">Descrição<input value={valor.descricao} onChange={e => setValor({ ...valor, descricao: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={valor.ativo} onChange={e => setValor({ ...valor, ativo: e.target.checked })} /> Ativo</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => {
          const body = { codigo: valor.codigo, descricao: valor.descricao, ativo: valor.ativo }
          return valor.id ? api(`/contabil/dimensoes/${valor.dimensao.id}/valores/${valor.id}`, { method: 'PUT', body }) : api(`/contabil/dimensoes/${valor.dimensao.id}/valores`, { body })
        }, setErro, () => { setValor(null); lista.recarregar() })}>Salvar</button></div></div></Modal>}
      {saldos && <Modal titulo={`Saldos por ${saldos.dim.descricao}`} onFechar={() => setSaldos(null)} largo>
        <div className="filtros"><label>De<input type="date" value={saldos.inicio} onChange={e => setSaldos({ ...saldos, inicio: e.target.value })} /></label>
          <label>Até<input type="date" value={saldos.fim} onChange={e => setSaldos({ ...saldos, fim: e.target.value })} /></label>
          <label>Contas iniciadas por<input value={saldos.conta} onChange={e => setSaldos({ ...saldos, conta: e.target.value })} /></label>
          <button onClick={() => verSaldos(saldos)}>Atualizar</button></div>
        {saldos.dado && <div className="tabela"><table><thead><tr><th>Valor</th><th className="num">Débitos</th><th className="num">Créditos</th><th className="num">Saldo</th></tr></thead>
          <tbody>{saldos.dado.linhas.map((l: any) => <tr key={l.valor_id ?? 'sem'} title={l.contas.map((c: any) => `${c.codigo} ${brl(c.saldo)}`).join('\n')}>
            <td>{l.codigo ? `${l.codigo} - ${l.descricao}` : <i>{l.descricao}</i>}</td><td className="num">{brl(l.debitos)}</td><td className="num">{brl(l.creditos)}</td><td className="num">{brl(l.saldo)}</td></tr>)}</tbody></table></div>}
      </Modal>}
    </>
  )
}

// ---- eventos de baixa e encargos ------------------------------------------------------------------

const FORMAS = ['DINHEIRO', 'CHEQUE', 'TED', 'PIX', 'BOLETO', 'CARTAO', 'DEBITO_AUTOMATICO', 'COMPENSACAO', 'OUTROS']

export function EventosBaixa() {
  const lista = useDado<any[]>('/contabil/eventos-baixa')
  const contas = useContas()
  const naturezas = useDado<any[]>('/cadastros/naturezas').dado ?? []
  const centros = useDado<any[]>('/contabil/centros-custo').dado ?? []
  const [erro, setErro] = useState('')
  const [edit, setEdit] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Eventos de baixa e encargos</h1>
        <button className="primario" onClick={() => setEdit({ tipo_titulo: 'RECEBER', campo: 'JUROS', natureza_id: '', forma_pagamento: '', conta_id: '', centro_custo_id: '', historico: '', ativo: true })}>Novo evento</button></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
      <p className="muted">Define a conta de cada parte da baixa — principal, juros, multa e desconto — por tipo de título, natureza e forma de pagamento. O evento mais
        específico vence (natureza + forma, natureza, forma, geral). Sem evento, a baixa usa os parâmetros contábeis (JUROS_RECEBIDOS/PAGOS, DESCONTOS_CONCEDIDOS/OBTIDOS)
        e a multa vai junto com os juros. No histórico: {'{verbo} {titulo} {parceiro} {campo}'}.</p>
      <div className="tabela"><table><thead><tr><th>Título</th><th>Componente</th><th>Natureza</th><th>Forma</th><th>Conta</th><th>Histórico</th><th></th></tr></thead>
        <tbody>{(lista.dado ?? []).map(e => <tr key={e.id} className={e.ativo ? '' : 'muted'}><td>{e.tipo_titulo}</td><td>{e.campo}</td>
          <td>{naturezas.find(n => n.id === e.natureza_id)?.descricao ?? 'todas'}</td><td>{e.forma_pagamento ?? 'todas'}</td>
          <td>{(() => { const c = contas.find(x => x.id === e.conta_id); return c ? `${c.codigo} - ${c.descricao}` : e.conta_id })()}</td><td>{e.historico ?? ''}</td>
          <td><button className="pequeno" onClick={() => setEdit({ ...e, natureza_id: e.natureza_id ?? '', forma_pagamento: e.forma_pagamento ?? '', centro_custo_id: e.centro_custo_id ?? '', historico: e.historico ?? '' })}>Editar</button>
            <button className="pequeno perigo" onClick={() => confirm('Excluir o evento?') && tentar(() => api(`/contabil/eventos-baixa/${e.id}`, { method: 'DELETE' }), setErro, lista.recarregar)}>Excluir</button></td></tr>)}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nenhum evento: a baixa usa os parâmetros contábeis.</div>}</div>
      {edit && <Modal titulo={edit.id ? 'Editar evento' : 'Novo evento'} onFechar={() => setEdit(null)}><div className="form">
        <label>Título<select value={edit.tipo_titulo} onChange={e => setEdit({ ...edit, tipo_titulo: e.target.value })}><option>RECEBER</option><option>PAGAR</option></select></label>
        <label>Componente<select value={edit.campo} onChange={e => setEdit({ ...edit, campo: e.target.value })}>{['PRINCIPAL', 'JUROS', 'MULTA', 'DESCONTO'].map(c => <option key={c}>{c}</option>)}</select></label>
        <label>Natureza<select value={edit.natureza_id} onChange={e => setEdit({ ...edit, natureza_id: e.target.value })}><option value="">Todas</option>{naturezas.map(n => <option key={n.id} value={n.id}>{n.codigo} {n.descricao}</option>)}</select></label>
        <label>Forma de pagamento<select value={edit.forma_pagamento} onChange={e => setEdit({ ...edit, forma_pagamento: e.target.value })}><option value="">Todas</option>{FORMAS.map(f => <option key={f}>{f}</option>)}</select></label>
        <label className="span2">Conta<ContaSel contas={contas} valor={edit.conta_id} onChange={v => setEdit({ ...edit, conta_id: v })} /></label>
        <label>Centro de custo<select value={edit.centro_custo_id} onChange={e => setEdit({ ...edit, centro_custo_id: e.target.value })}><option value="" />{centros.map(c => <option key={c.id} value={c.id}>{c.codigo} {c.descricao}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={edit.ativo} onChange={e => setEdit({ ...edit, ativo: e.target.checked })} /> Ativo</label>
        <label className="span4">Histórico<input value={edit.historico} onChange={e => setEdit({ ...edit, historico: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => {
          const body = { ...edit, natureza_id: Number(edit.natureza_id) || null, forma_pagamento: edit.forma_pagamento || null, conta_id: Number(edit.conta_id),
            centro_custo_id: Number(edit.centro_custo_id) || null, historico: edit.historico || null }
          return edit.id ? api(`/contabil/eventos-baixa/${edit.id}`, { method: 'PUT', body }) : api('/contabil/eventos-baixa', { body })
        }, setErro, () => { setEdit(null); lista.recarregar() })}>Salvar</button></div></div></Modal>}
    </>
  )
}

// ---- reconhecimento de receita --------------------------------------------------------------------

export function Receitas() {
  const lista = useDado<any[]>('/contabil/receitas')
  const contas = useContas()
  const clientes = useDado<any[]>('/cadastros/parceiros?eh_cliente=true').dado ?? []
  const [erro, setErro] = useState('')
  const [novo, setNovo] = useState<any | null>(null)
  const [aberto, setAberto] = useState<any | null>(null)
  const [fat, setFat] = useState({ valor: '', data: hoje(), vencimento: hoje() })
  const [comp, setComp] = useState(hoje().slice(0, 7))
  const [msg, setMsg] = useState('')
  const recarregar = (c?: any) => { lista.recarregar(); if (c) setAberto(c) }
  const acao = (caminho: string, body?: unknown) => tentar(async () => recarregar(await api(caminho, { body: body ?? {} })), setErro)
  return (
    <>
      <div className="topo"><h1>Reconhecimento de receita (CPC 47)</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <input type="month" value={comp} onChange={e => setComp(e.target.value)} />
          <button onClick={() => tentar(async () => { const r: any = await api('/contabil/receitas/reconhecer-competencia', { body: { competencia: comp } })
            setMsg(`${r.contratos} contrato(s), ${brl(r.reconhecido)} reconhecido(s)${r.falhas.length ? ` · falhas: ${r.falhas.map((f: any) => `${f.numero} (${f.erro})`).join('; ')}` : ''}`) }, setErro, lista.recarregar)}>Reconhecer competência</button>
          <button className="primario" onClick={() => setNovo({ parceiro_id: '', numero: '', descricao: '', valor_total: '', data_contrato: hoje(), conta_receita_id: '', conta_diferida_id: '', conta_ativo_contrato_id: '',
            obrigacoes: [{ descricao: '', preco_individual: '', metodo: 'LINEAR', inicio: hoje(), fim: '' }] })}>Novo contrato</button></div></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">O preço do contrato é alocado às obrigações de desempenho pelo preço de venda isolado. A receita sai do passivo de contrato (o que já foi faturado)
        ou vai ao ativo de contrato (receita antes da fatura): linear pro rata dia, por percentual concluído ou de uma vez na entrega.</p>
      <div className="tabela"><table><thead><tr><th>Contrato</th><th>Cliente</th><th className="num">Valor</th><th className="num">Faturado</th><th className="num">Reconhecido</th>
        <th className="num">Passivo de contrato</th><th className="num">Ativo de contrato</th><th>Situação</th></tr></thead>
        <tbody>{(lista.dado ?? []).map(c => <tr key={c.id} className="clicavel" onClick={() => setAberto(c)}><td>{c.numero} — {c.descricao}</td><td>{c.parceiro}</td>
          <td className="num">{brl(c.valor_total)}</td><td className="num">{brl(c.faturado)}</td><td className="num">{brl(c.reconhecido)}</td>
          <td className="num">{brl(c.passivo_contrato)}</td><td className="num">{brl(c.ativo_contrato)}</td><td><Est e={c.estado} /></td></tr>)}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nenhum contrato.</div>}</div>
      {aberto && <Modal titulo={`Contrato ${aberto.numero}`} onFechar={() => setAberto(null)} largo>
        <p>{aberto.descricao} · {aberto.parceiro} · {brl(aberto.valor_total)} · a faturar {brl(aberto.a_faturar)} · a reconhecer {brl(aberto.a_reconhecer)}</p>
        <h3>Obrigações de desempenho</h3>
        <table><thead><tr><th>Obrigação</th><th>Método</th><th className="num">Preço isolado</th><th className="num">Alocado</th><th className="num">Reconhecido</th><th>Progresso</th></tr></thead>
          <tbody>{aberto.obrigacoes.map((o: any) => <tr key={o.id}><td>{o.descricao}</td><td>{o.metodo}{o.metodo === 'LINEAR' && <div className="muted">{dataBR(o.inicio)} a {dataBR(o.fim)}</div>}</td>
            <td className="num">{brl(o.preco_individual)}</td><td className="num">{brl(o.preco_alocado)}</td><td className="num">{brl(o.reconhecido)}</td>
            <td>{o.metodo === 'PERCENTUAL' && aberto.estado === 'ATIVO' && <input type="number" min={0} max={100} defaultValue={Number(o.percentual_concluido)} style={{ width: 70 }}
              onBlur={e => Number(e.target.value) !== Number(o.percentual_concluido) && acao(`/contabil/receitas/${aberto.id}/obrigacoes/${o.id}`, { percentual_concluido: Number(e.target.value) })} />}
              {o.metodo === 'PONTO' && (o.concluida_em ? `entregue em ${dataBR(o.concluida_em)}` : aberto.estado === 'ATIVO' &&
                <button className="pequeno" onClick={() => acao(`/contabil/receitas/${aberto.id}/obrigacoes/${o.id}`, { concluida_em: hoje() })}>Marcar entregue</button>)}</td></tr>)}</tbody></table>
        {aberto.estado === 'ATIVO' && <div className="card form">
          <label>Valor a faturar<input type="number" value={fat.valor} onChange={e => setFat({ ...fat, valor: e.target.value })} /></label>
          <label>Data<input type="date" value={fat.data} onChange={e => setFat({ ...fat, data: e.target.value })} /></label>
          <label>Vencimento<input type="date" value={fat.vencimento} onChange={e => setFat({ ...fat, vencimento: e.target.value })} /></label>
          <div className="botoes"><button onClick={() => acao(`/contabil/receitas/${aberto.id}/faturar`, { ...fat, valor: Number(fat.valor) })}>Faturar</button>
            <button onClick={() => acao(`/contabil/receitas/${aberto.id}/reconhecer`, { ate: hoje() })}>Reconhecer até hoje</button>
            <button className="perigo" onClick={() => confirm('Cancelar o contrato?') && acao(`/contabil/receitas/${aberto.id}/cancelar`)}>Cancelar</button></div></div>}
        <h3>Movimentos</h3>
        <table><thead><tr><th>Data</th><th>Tipo</th><th>Histórico</th><th className="num">Valor</th></tr></thead>
          <tbody>{aberto.movimentos.map((m: any) => <tr key={m.id}><td>{dataBR(m.data)}</td><td>{m.tipo}</td><td>{m.historico}</td><td className="num">{brl(m.valor)}</td></tr>)}</tbody></table>
      </Modal>}
      {novo && <Modal titulo="Novo contrato" onFechar={() => setNovo(null)} largo><div className="form">
        <label>Número<input value={novo.numero} onChange={e => setNovo({ ...novo, numero: e.target.value })} /></label>
        <label className="span2">Cliente<select value={novo.parceiro_id} onChange={e => setNovo({ ...novo, parceiro_id: e.target.value })}><option value="" />{clientes.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label>Data<input type="date" value={novo.data_contrato} onChange={e => setNovo({ ...novo, data_contrato: e.target.value })} /></label>
        <label className="span3">Descrição<input value={novo.descricao} onChange={e => setNovo({ ...novo, descricao: e.target.value })} /></label>
        <label>Valor total<input type="number" value={novo.valor_total} onChange={e => setNovo({ ...novo, valor_total: e.target.value })} /></label>
        <label className="span2">Conta de receita<ContaSel contas={contas} valor={novo.conta_receita_id} onChange={v => setNovo({ ...novo, conta_receita_id: v })} /></label>
        <label className="span2">Passivo de contrato<ContaSel contas={contas} valor={novo.conta_diferida_id} onChange={v => setNovo({ ...novo, conta_diferida_id: v })} /></label>
        <label className="span2">Ativo de contrato (receita antes da fatura)<ContaSel contas={contas} vazio="—" valor={novo.conta_ativo_contrato_id} onChange={v => setNovo({ ...novo, conta_ativo_contrato_id: v })} /></label>
      </div>
        <h3>Obrigações de desempenho</h3>
        <table><thead><tr><th>Descrição</th><th className="num">Preço isolado</th><th>Método</th><th>Início</th><th>Fim</th><th /></tr></thead>
          <tbody>{novo.obrigacoes.map((o: any, i: number) => { const set = (k: string, v: string) => setNovo({ ...novo, obrigacoes: novo.obrigacoes.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><input value={o.descricao} onChange={e => set('descricao', e.target.value)} /></td>
              <td><input type="number" value={o.preco_individual} onChange={e => set('preco_individual', e.target.value)} style={{ width: 110 }} /></td>
              <td><select value={o.metodo} onChange={e => set('metodo', e.target.value)}><option>LINEAR</option><option>PERCENTUAL</option><option>PONTO</option></select></td>
              <td>{o.metodo === 'LINEAR' && <input type="date" value={o.inicio} onChange={e => set('inicio', e.target.value)} />}</td>
              <td>{o.metodo === 'LINEAR' && <input type="date" value={o.fim} onChange={e => set('fim', e.target.value)} />}</td>
              <td>{novo.obrigacoes.length > 1 && <button className="pequeno perigo" onClick={() => setNovo({ ...novo, obrigacoes: novo.obrigacoes.filter((_: any, j: number) => j !== i) })}>×</button>}</td></tr> })}</tbody></table>
        <div className="botoes"><button onClick={() => setNovo({ ...novo, obrigacoes: [...novo.obrigacoes, { descricao: '', preco_individual: '', metodo: 'PONTO', inicio: '', fim: '' }] })}>+ Obrigação</button>
          <button className="primario" onClick={() => tentar(() => api('/contabil/receitas', { body: {
            ...novo, parceiro_id: Number(novo.parceiro_id), valor_total: Number(novo.valor_total), conta_receita_id: Number(novo.conta_receita_id),
            conta_diferida_id: Number(novo.conta_diferida_id), conta_ativo_contrato_id: Number(novo.conta_ativo_contrato_id) || null,
            obrigacoes: novo.obrigacoes.map((o: any) => ({ descricao: o.descricao, preco_individual: Number(o.preco_individual), metodo: o.metodo,
              inicio: o.metodo === 'LINEAR' ? o.inicio || null : null, fim: o.metodo === 'LINEAR' ? o.fim || null : null })) } }), setErro, () => { setNovo(null); lista.recarregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- espelhos intercompany ------------------------------------------------------------------------

export function EspelhosConsolidacao() {
  const coligadas = useDado<any[]>('/coligadas').dado ?? []
  const [sel, setSel] = useState<number[]>([])
  const [data, setData] = useState(hoje())
  const [grupo, setGrupo] = useState('PADRAO')
  const lista = useDado<any[]>(`/contabil/consolidacao/espelhos?data_base=${data}&grupo=${grupo}`)
  const [erro, setErro] = useState('')
  const nome = (id: number) => coligadas.find(c => c.id === id)?.nome_fantasia ?? coligadas.find(c => c.id === id)?.razao_social ?? id
  return (
    <>
      <div className="topo"><h1>Espelhos intercompany</h1></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
      <p className="muted">Casa o a receber de uma coligada com o a pagar da outra (títulos em aberto na data) e elimina os dois lados juntos na consolidação. A diferença
        (nota em trânsito, título lançado de um lado só) fica como divergência para justificar. Com espelhos gerados, a consolidação da data usa os pares casados.</p>
      <div className="card form">
        <label className="span2">Coligadas<select multiple value={sel.map(String)} onChange={e => setSel(Array.from(e.target.selectedOptions).map(o => Number(o.value)))} style={{ minHeight: 80 }}>
          {coligadas.map(c => <option key={c.id} value={c.id}>{c.codigo} {c.nome_fantasia ?? c.razao_social}</option>)}</select></label>
        <label>Data-base<input type="date" value={data} onChange={e => setData(e.target.value)} /></label>
        <label>Grupo<input value={grupo} onChange={e => setGrupo(e.target.value)} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => api('/contabil/consolidacao/espelhos', { body: { coligadas: sel, data_base: data, grupo } }), setErro, lista.recarregar)}>Gerar espelhos</button></div>
      </div>
      <div className="tabela"><table><thead><tr><th>Credora → devedora</th><th className="num">A receber</th><th className="num">A pagar</th><th className="num">Eliminado</th><th className="num">Diferença</th><th>Situação</th><th>Justificativa</th></tr></thead>
        <tbody>{(lista.dado ?? []).map(e => <tr key={e.id} title={e.titulos.map((t: any) => `${t.tipo} ${t.documento} ${t.saldo}`).join('\n')}>
          <td>{nome(e.coligada_credora_id)} → {nome(e.coligada_devedora_id)}<div className="muted">{e.conta_receber} × {e.conta_pagar}</div></td>
          <td className="num">{brl(e.saldo_receber)}</td><td className="num">{brl(e.saldo_pagar)}</td><td className="num">{brl(e.eliminado)}</td><td className="num">{brl(e.diferenca)}</td>
          <td><Est e={e.situacao} /></td><td>{e.justificativa ?? (e.situacao === 'DIVERGENTE' && <button className="pequeno" onClick={() => { const j = prompt('Justificativa da diferença:'); if (j) tentar(() => api(`/contabil/consolidacao/espelhos/${e.id}/justificar`, { body: { justificativa: j } }), setErro, lista.recarregar) }}>Justificar</button>)}</td></tr>)}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nenhum espelho para a data.</div>}</div>
    </>
  )
}
