// Agenda de entrega (V10-LOG-02, claude-2 — pacote A2)
import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, num } from '../api'
import Modal from '../components/Modal'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const ROTULO: Record<string, string> = { PROPOSTO: 'Aguardando o cliente', CONFIRMADO: 'Confirmada', OUTRA_JANELA: 'Cliente pediu outra janela', NO_ROTEIRO: 'No roteiro', CANCELADO: 'Cancelada' }
const ABERTOS = ['PROPOSTO', 'OUTRA_JANELA', 'CONFIRMADO']

export function AgendaEntrega() {
  const [lista, setLista] = useState<any[]>([])
  const [equipes, setEquipes] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [novo, setNovo] = useState<any | null>(null)
  const [props, setProps] = useState<any[]>([])
  const [eq, setEq] = useState<any | null>(null)
  const [acao, setAcao] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>('/logistica/agenda').then(setLista).catch(e => setErro(e.message))
    api<any[]>('/logistica/agenda/equipes').then(setEquipes).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const propor = () => tentar(async () => setProps(await api<any[]>(`/logistica/agenda/propostas?movimento_id=${novo.movimento_id}`)), setErro)
  const reservar = (p: any) => tentar(() => api('/logistica/agenda', { method: 'POST', body: {
    movimento_id: Number(novo.movimento_id), equipe_id: p.equipe_id, data: p.data, slot_inicio: p.slot_inicio,
    contrato_id: novo.contrato_id ? Number(novo.contrato_id) : null, ambiente_id: novo.ambiente_id ? Number(novo.ambiente_id) : null } }), setErro,
    () => { setNovo(null); setProps([]); carregar() })
  const post = (a: any, caminho: string, body: any) => tentar(() => api(`/logistica/agenda/${a.id}/${caminho}`, { method: 'POST', body }), setErro, () => { setAcao(null); carregar() })
  return (
    <>
      <div className="topo"><h1>Agenda de entrega</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setEq({ nome: '', hora_inicio: '08:00', hora_fim: '17:00', duracao_slot_min: 120, capacidade_kg_dia: 5000 })}>Nova equipe</button>
          <button className="primario" onClick={() => { setProps([]); setNovo({ movimento_id: '', contrato_id: '', ambiente_id: '' }) }}>Agendar entrega</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Cliente</th><th>Data</th><th>Janela</th><th>Equipe</th><th className="num">kg</th><th>Situação</th><th>Recebe</th><th></th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id}><td>{a.numero}</td><td>{a.cliente}</td><td>{dataBR(a.data)}</td><td>{a.slot_inicio}–{a.slot_fim}</td><td>{a.equipe}</td><td className="num">{num(a.peso_kg)}</td>
          <td>{ROTULO[a.status] ?? a.status}{a.janela_sugerida && <div className="alerta">{a.janela_sugerida}</div>}{!a.prontidao_ok && <div className="alerta">{a.prontidao_obs}</div>}</td><td>{a.responsavel_recebimento ?? '—'}</td>
          <td className="botoes">{a.status === 'PROPOSTO' && <button onClick={() => setAcao({ tipo: 'resp', a, responsavel: '', canal: 'TELEFONE', janela: '' })}>Registrar resposta</button>}
            {ABERTOS.includes(a.status) && <button onClick={() => setAcao({ tipo: 'reag', a, data: a.data, slot: a.slot_inicio })}>Reagendar</button>}
            {a.pode_incluir_no_roteiro && <button onClick={() => setAcao({ tipo: 'rot', a, roteiro_id: '', latitude: '', longitude: '' })}>Pôr no roteiro</button>}
            {ABERTOS.includes(a.status) && <button onClick={() => setAcao({ tipo: 'canc', a, motivo: '' })}>Cancelar</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma entrega agendada.</div>}</div>
      <h2>Equipes</h2>
      <div className="tabela"><table><thead><tr><th>Equipe</th><th>Jornada</th><th className="num">Slot (min)</th><th className="num">Capacidade/dia (kg)</th><th>Ativa</th></tr></thead>
        <tbody>{equipes.map(e => <tr key={e.id}><td>{e.nome}</td><td>{e.hora_inicio}–{e.hora_fim}</td><td className="num">{e.duracao_slot_min}</td><td className="num">{num(e.capacidade_kg_dia)}</td><td>{e.ativa ? 'sim' : 'não'}</td></tr>)}</tbody></table>
        {equipes.length === 0 && <div className="vazio">Cadastre ao menos uma equipe para propor horários.</div>}</div>
      {novo && <Modal titulo="Agendar entrega" largo onFechar={() => setNovo(null)}>
        <div className="form">
          <label>Pedido (id do movimento)<input type="number" value={novo.movimento_id} onChange={e => setNovo({ ...novo, movimento_id: e.target.value })} /></label>
          <label>Contrato da engenharia (opcional)<input type="number" value={novo.contrato_id} onChange={e => setNovo({ ...novo, contrato_id: e.target.value })} /></label>
          <label>Ambiente (opcional)<input type="number" value={novo.ambiente_id} onChange={e => setNovo({ ...novo, ambiente_id: e.target.value })} /></label></div>
        <div className="botoes"><button onClick={propor} disabled={!novo.movimento_id}>Propor horários</button></div>
        {props.length > 0 && <div className="tabela"><table><thead><tr><th>Data</th><th>Janela</th><th>Equipe</th><th className="num">Sobra no dia (kg)</th><th></th></tr></thead>
          <tbody>{props.map((p, i) => <tr key={i}><td>{dataBR(p.data)}</td><td>{p.slot_inicio}–{p.slot_fim}</td><td>{p.equipe}</td><td className="num">{num(p.capacidade_restante_kg)}</td><td><button className="primario" onClick={() => reservar(p)}>Reservar</button></td></tr>)}</tbody></table></div>}
      </Modal>}
      {eq && <Modal titulo="Nova equipe" onFechar={() => setEq(null)}>
        <div className="form">
          <label className="span2">Nome<input value={eq.nome} onChange={e => setEq({ ...eq, nome: e.target.value })} /></label>
          <label>Início<input type="time" value={eq.hora_inicio} onChange={e => setEq({ ...eq, hora_inicio: e.target.value })} /></label>
          <label>Fim<input type="time" value={eq.hora_fim} onChange={e => setEq({ ...eq, hora_fim: e.target.value })} /></label>
          <label>Slot (min)<input type="number" value={eq.duracao_slot_min} onChange={e => setEq({ ...eq, duracao_slot_min: Number(e.target.value) })} /></label>
          <label>Capacidade/dia (kg)<input type="number" value={eq.capacidade_kg_dia} onChange={e => setEq({ ...eq, capacidade_kg_dia: Number(e.target.value) })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/logistica/agenda/equipes', { method: 'POST', body: eq }), setErro, () => { setEq(null); carregar() })}>Salvar</button></div>
      </Modal>}
      {acao && <Modal titulo={`Entrega ${acao.a.numero}`} onFechar={() => setAcao(null)}>
        {acao.tipo === 'resp' && <><div className="form">
          <label>Canal<select value={acao.canal} onChange={e => setAcao({ ...acao, canal: e.target.value })}><option>TELEFONE</option><option>EMAIL</option></select></label>
          <label className="span2">Quem vai receber<input value={acao.responsavel} onChange={e => setAcao({ ...acao, responsavel: e.target.value })} /></label>
          <label className="span2">Ou janela pedida pelo cliente<input value={acao.janela} onChange={e => setAcao({ ...acao, janela: e.target.value })} /></label></div>
          <div className="botoes"><button className="primario" onClick={() => post(acao.a, 'resposta-cliente', { acao: 'CONFIRMAR', canal: acao.canal, responsavel_recebimento: acao.responsavel })}>Cliente confirmou</button>
            <button onClick={() => post(acao.a, 'resposta-cliente', { acao: 'OUTRA_JANELA', canal: acao.canal, janela_sugerida: acao.janela })}>Pediu outra janela</button></div></>}
        {acao.tipo === 'reag' && <><div className="form">
          <label>Data<input type="date" value={acao.data} onChange={e => setAcao({ ...acao, data: e.target.value })} /></label>
          <label>Início do slot<input type="time" value={acao.slot} onChange={e => setAcao({ ...acao, slot: e.target.value })} /></label></div>
          <div className="botoes"><button className="primario" onClick={() => post(acao.a, 'reagendar', { data: acao.data, slot_inicio: acao.slot })}>Reagendar</button></div></>}
        {acao.tipo === 'rot' && <><div className="form">
          <label>Roteiro (id)<input type="number" value={acao.roteiro_id} onChange={e => setAcao({ ...acao, roteiro_id: e.target.value })} /></label>
          <label>Latitude<input type="number" value={acao.latitude} onChange={e => setAcao({ ...acao, latitude: e.target.value })} /></label>
          <label>Longitude<input type="number" value={acao.longitude} onChange={e => setAcao({ ...acao, longitude: e.target.value })} /></label></div>
          <div className="botoes"><button className="primario" onClick={() => post(acao.a, 'roteiro', { roteiro_id: Number(acao.roteiro_id), latitude: Number(acao.latitude), longitude: Number(acao.longitude) })}>Incluir no roteiro</button></div></>}
        {acao.tipo === 'canc' && <><div className="form"><label className="span2">Motivo<input value={acao.motivo} onChange={e => setAcao({ ...acao, motivo: e.target.value })} /></label></div>
          <div className="botoes"><button className="primario" onClick={() => post(acao.a, 'cancelar', { motivo: acao.motivo })}>Cancelar entrega</button></div></>}
      </Modal>}
    </>
  )
}
