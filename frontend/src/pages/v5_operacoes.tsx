import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'

/** v5 domínios 07 e 08: inspeção de retorno (devolução não volta ao vendável sem laudo) e crédito (limite e
 *  exceção aprovados por outra pessoa). */

export function InspecoesRetorno() {
  const { pode } = useAuth()
  const [estado, setEstado] = useState('PENDENTE')
  const [lista, setLista] = useState<any[]>([])
  const [dec, setDec] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`/estoque/inspecoes-retorno?estado=${estado}`).then(setLista).catch(e => setErro(e.message)) }, [estado])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Inspeção de retorno</h1></div>
    <p className="muted">A devolução de venda volta ao estoque físico retida (fora do disponível). Liberar devolve ao vendável; rejeitar baixa como descarte pelo custo médio, com o laudo no kardex.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="abas">{['PENDENTE', 'LIBERADO', 'BAIXADO'].map(e => <button key={e} className={estado === e ? 'ativa' : ''} onClick={() => setEstado(e)}>{e === 'PENDENTE' ? 'Pendentes' : e === 'LIBERADO' ? 'Liberados' : 'Descartados'}</button>)}</div>
    <table><thead><tr><th>#</th><th>Produto</th><th className="num">Qtd.</th><th>Cliente</th><th>Motivo da devolução</th><th>Recebido</th><th>Laudo</th><th></th></tr></thead>
      <tbody>{lista.map(i => <tr key={i.id}><td>{i.id}</td><td>{i.produto}</td><td className="num">{Number(i.quantidade)}</td><td>{i.cliente ?? '—'}</td><td>{i.motivo_devolucao ?? '—'}</td>
        <td>{dataBR(i.criado_em)}</td><td>{i.laudo ? <>{i.laudo}<div className="muted">{i.inspetor}</div></> : '—'}</td>
        <td>{i.estado === 'PENDENTE' && pode('QUA_INSPECOES', 'alterar') && <button className="pequeno primario" onClick={() => setDec({ i, liberar: true, laudo: '' })}>Inspecionar</button>}</td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nada aqui.</div>}
    {dec && <Modal titulo={`Inspeção do retorno ${dec.i.id}`} onFechar={() => setDec(null)}>
      <div className="form">
        <label className="check"><input type="radio" checked={dec.liberar} onChange={() => setDec({ ...dec, liberar: true })} />Liberar para venda</label>
        <label className="check"><input type="radio" checked={!dec.liberar} onChange={() => setDec({ ...dec, liberar: false })} />Rejeitar (descarte)</label>
        <label className="span4">Laudo (15+ caracteres)<textarea rows={3} value={dec.laudo} onChange={e => setDec({ ...dec, laudo: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={async () => {
        try { setErro(''); await api(`/estoque/inspecoes-retorno/${dec.i.id}/decidir`, { body: { liberar: dec.liberar, laudo: dec.laudo } }); setDec(null); carregar() } catch (e: any) { setErro(e.message) }
      }}>Registrar</button></div>
    </Modal>}
  </>
}

export function CreditoAprovacoes() {
  const { pode } = useAuth()
  const [limites, setLimites] = useState<any[]>([])
  const [excecoes, setExcecoes] = useState<any[]>([])
  const [clientes, setClientes] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [dec, setDec] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const carregar = useCallback(() => {
    api<any[]>('/cadastros/credito/solicitacoes-limite').then(setLimites).catch(e => setErro(e.message))
    api<any[]>('/cadastros/credito/excecoes').then(setExcecoes).catch(() => setExcecoes([]))
  }, [])
  useEffect(() => { carregar(); api<any>('/cadastros/parceiros?eh_cliente=true').then(r => setClientes(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setClientes([])) }, [carregar])
  const exec = async (fn: () => Promise<any>, msg: string) => { try { setErro(''); setOk(''); await fn(); setOk(msg); carregar(); return true } catch (e: any) { setErro(e.message); return false } }
  return <>
    <div className="topo"><h1>Crédito — limites e exceções</h1>
      <div className="botoes" style={{ marginTop: 0 }}>{pode('CAD_CREDITO', 'alterar') && <button onClick={() => setForm({ tipo: 'limite', parceiro_id: '', limite_novo: '', justificativa: '' })}>Solicitar limite</button>}
        {pode('CAD_CREDITO', 'incluir') && <button className="primario" onClick={() => setForm({ tipo: 'excecao', parceiro_id: '', valor: '', validade: hoje(7), motivo: '' })}>Pedir exceção</button>}</div></div>
    <p className="muted">O limite não sobe por edição do cadastro: só por solicitação decidida por outra pessoa (redução é imediata). A exceção cobre um valor até a validade, uma única vez, e nunca um bloqueio manual. Quem pede não aprova.</p>
    {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}
    <div className="cards"><Kpi rotulo="Limites pendentes" valor={limites.filter(x => x.estado === 'PENDENTE').length} /><Kpi rotulo="Exceções pendentes" valor={excecoes.filter(x => x.estado === 'PENDENTE').length} /><Kpi rotulo="Exceções aprovadas em aberto" valor={excecoes.filter(x => x.estado === 'APROVADA').length} /></div>
    <h2>Solicitações de limite</h2>
    <table><thead><tr><th>Cliente</th><th className="num">Atual</th><th className="num">Pedido</th><th>Justificativa</th><th>Solicitante</th><th>Situação</th><th></th></tr></thead>
      <tbody>{limites.map(s => <tr key={s.id}><td>{s.parceiro}</td><td className="num">{brl(s.limite_atual)}</td><td className="num">{brl(s.limite_novo)}</td><td>{s.justificativa}</td>
        <td>{s.solicitante}</td><td><Situacao s={s.estado} />{s.parecer && <div className="muted">{s.decidido_por}: {s.parecer}</div>}</td>
        <td>{s.estado === 'PENDENTE' && pode('CAD_CREDITO', 'aprovar') && <button className="pequeno" onClick={() => setDec({ url: `/cadastros/credito/solicitacoes-limite/${s.id}/decidir`, aprovar: true, parecer: '' })}>Decidir</button>}</td></tr>)}</tbody></table>
    {limites.length === 0 && <div className="vazio">Nenhuma solicitação.</div>}
    <h2>Exceções de crédito</h2>
    <table><thead><tr><th>Cliente</th><th className="num">Valor</th><th>Validade</th><th>Motivo</th><th>Solicitante</th><th>Situação</th><th></th></tr></thead>
      <tbody>{excecoes.map(e => <tr key={e.id}><td>{e.parceiro}</td><td className="num">{brl(e.valor)}</td><td>{dataBR(e.validade)}</td><td>{e.motivo}</td><td>{e.solicitante}</td>
        <td><Situacao s={e.estado} />{e.usada_em && <div className="muted">usada em {dataBR(e.usada_em)}</div>}</td>
        <td>{e.estado === 'PENDENTE' && pode('CAD_CREDITO', 'aprovar') && <button className="pequeno" onClick={() => setDec({ url: `/cadastros/credito/excecoes/${e.id}/decidir`, aprovar: true, parecer: '' })}>Decidir</button>}</td></tr>)}</tbody></table>
    {excecoes.length === 0 && <div className="vazio">Nenhuma exceção.</div>}
    {form && <Modal titulo={form.tipo === 'limite' ? 'Solicitar limite' : 'Pedir exceção de crédito'} onFechar={() => setForm(null)}>
      <div className="form">
        <label className="span2">Cliente<select value={form.parceiro_id} onChange={e => setForm({ ...form, parceiro_id: Number(e.target.value) })}><option value="">—</option>
          {clientes.map(c => <option key={c.id} value={c.id}>{c.nome} (limite {brl(c.limite_credito)})</option>)}</select></label>
        {form.tipo === 'limite' ? <label>Novo limite<input type="number" value={form.limite_novo} onChange={e => setForm({ ...form, limite_novo: e.target.value })} /></label>
          : <><label>Valor<input type="number" value={form.valor} onChange={e => setForm({ ...form, valor: e.target.value })} /></label>
            <label>Validade (até 30 dias)<input type="date" value={form.validade} onChange={e => setForm({ ...form, validade: e.target.value })} /></label></>}
        <label className="span4">{form.tipo === 'limite' ? 'Justificativa' : 'Motivo'} (15+ caracteres)<textarea rows={2} value={form.tipo === 'limite' ? form.justificativa : form.motivo}
          onChange={e => setForm({ ...form, [form.tipo === 'limite' ? 'justificativa' : 'motivo']: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={async () => {
        const { tipo, ...d } = form
        const ok = tipo === 'limite'
          ? await exec(() => api('/cadastros/credito/solicitacoes-limite', { body: { parceiro_id: d.parceiro_id, limite_novo: Number(d.limite_novo), justificativa: d.justificativa } }), 'Solicitação registrada (ou redução aplicada).')
          : await exec(() => api('/cadastros/credito/excecoes', { body: { parceiro_id: d.parceiro_id, valor: Number(d.valor), validade: d.validade, motivo: d.motivo } }), 'Exceção pedida.')
        if (ok) setForm(null)
      }}>Enviar</button></div>
    </Modal>}
    {dec && <Modal titulo="Decidir" onFechar={() => setDec(null)} estreito>
      <label className="check"><input type="radio" checked={dec.aprovar} onChange={() => setDec({ ...dec, aprovar: true })} />Aprovar</label>
      <label className="check"><input type="radio" checked={!dec.aprovar} onChange={() => setDec({ ...dec, aprovar: false })} />Recusar</label>
      <label>Parecer (10+ caracteres)<textarea rows={2} value={dec.parecer} onChange={e => setDec({ ...dec, parecer: e.target.value })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(dec.url, { body: { aprovar: dec.aprovar, parecer: dec.parecer } }), 'Decidido.')) setDec(null) }}>Confirmar</button></div>
    </Modal>}
  </>
}

export function RejeicoesNFe() {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>('/fiscal/rejeicoes').then(setLista).catch(e => setErro(e.message)) }, [])
  return <>
    <div className="topo"><h1>Painel de rejeições da NF-e</h1></div>
    <p className="muted">Cada rejeição fica registrada com o XML enviado. A NF-e rejeitada só é retransmitida depois de corrigida a causa (XML regerado), exceto rejeições transitórias do serviço da SEFAZ.</p>
    {erro && <div className="erro">{erro}</div>}
    <table><thead><tr><th>NF-e</th><th>cStat</th><th>Motivo</th><th>Em</th><th>Situação atual</th><th>Pode retransmitir?</th></tr></thead>
      <tbody>{lista.map(r => <tr key={r.id}><td>{r.numero ?? r.movimento_id}</td><td>{r.cstat}</td><td>{r.motivo}</td><td>{new Date(r.em).toLocaleString('pt-BR')}</td>
        <td><Situacao s={r.situacao_atual ?? '—'} /></td><td>{r.transitoria ? 'sim (transitória)' : r.xml_mudou ? 'sim (XML corrigido)' : <span className="status ABERTO">não: corrija a causa</span>}</td></tr>)}</tbody></table>
    {lista.length === 0 && <div className="vazio">Nenhuma rejeição registrada.</div>}
  </>
}

export function VersoesRegrasFiscais() {
  const [regras, setRegras] = useState<any[]>([])
  const [sel, setSel] = useState('')
  const [versoes, setVersoes] = useState<any[]>([])
  useEffect(() => { api<any>('/fiscal/regras').then(r => setRegras(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setRegras([])) }, [])
  useEffect(() => { if (sel) api<any[]>(`/fiscal/regras/${sel}/versoes`).then(setVersoes).catch(() => setVersoes([])) }, [sel])
  return <>
    <div className="topo"><h1>Versões das regras de tributação</h1></div>
    <p className="muted">A seleção da regra é determinística (prioridade, especificidade e, no empate, a mais antiga). Cada alteração guarda a versão anterior; o documento emitido mantém o cálculo da época.</p>
    <div className="filtros"><label>Regra<select value={sel} onChange={e => setSel(e.target.value)}><option value="">Selecione</option>{regras.map(r => <option key={r.id} value={r.id}>{r.descricao} ({r.operacao})</option>)}</select></label></div>
    {versoes.map(v => <div key={v.numero} className="card" style={{ marginBottom: 12 }}>
      <strong>Versão {v.numero}</strong> <span className="muted">substituída em {new Date(v.alterada_em).toLocaleString('pt-BR')} por {v.alterada_por ?? '—'}</span>
      <table><tbody>{Object.entries(v.valores).filter(([, x]) => x != null).map(([k, x]) => <tr key={k}><th>{k}</th><td>{String(x)}</td></tr>)}</tbody></table>
    </div>)}
    {sel && versoes.length === 0 && <div className="vazio">Regra nunca alterada.</div>}
  </>
}
