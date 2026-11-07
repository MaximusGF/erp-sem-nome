import { useCallback, useEffect, useState } from 'react'
import { api, dataBR } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Monitor dos 18 fluxos de integração (v6) e saneamento cadastral multissistema (F17). */

export function MonitorFluxos() {
  const [fl, setFl] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [aberto, setAberto] = useState<string | null>(null)
  useEffect(() => { api<any[]>('/integracoes/fluxos').then(setFl).catch(e => setErro(e.message)) }, [])
  const total = fl.reduce((s, f) => s + f.total, 0)
  const pend = fl.reduce((s, f) => s + f.pendentes, 0)
  return (
    <>
      <div className="topo"><h1>Fluxos de integração (F01–F18)</h1></div>
      <p className="muted">Cada fluxo publica eventos tipificados no ponto de origem (mesma transação), com correlation_id e sem duplicar quando o comando se repete. Nenhum fluxo muda dado de outro setor sozinho.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="cards"><Kpi rotulo="Fluxos" valor={fl.length} /><Kpi rotulo="Eventos (últimos)" valor={total} /><Kpi rotulo="Pendentes de entrega" valor={pend} alerta={pend > 0} /></div>
      <table><thead><tr><th>Fluxo</th><th>Emissor → receptor</th><th>Eventos</th><th>Invariante</th><th>Último</th></tr></thead>
        <tbody>{fl.map(f => <>
          <tr key={f.id} style={{ cursor: 'pointer' }} onClick={() => setAberto(aberto === f.id ? null : f.id)}>
            <td><strong>{f.id}</strong> {f.nome}</td><td>{f.emissor} → {f.receptor}</td>
            <td>{Object.entries(f.eventos).map(([t, n]) => `${t}: ${n}`).join(' · ')}{f.pendentes > 0 && <span className="status ABERTO"> {f.pendentes} pendente(s)</span>}</td>
            <td className="muted">{f.invariante}</td><td>{f.ultimo ? new Date(f.ultimo).toLocaleString('pt-BR') : '—'}</td></tr>
          {aberto === f.id && <tr key={`${f.id}-d`}><td colSpan={5}>
            {f.amostra.length === 0 ? <span className="muted">Nenhum evento ainda.</span> : <table><thead><tr><th>Evento</th><th>Agregado</th><th>Situação</th><th>Correlation</th><th>Em</th></tr></thead>
              <tbody>{f.amostra.map((a: any, k: number) => <tr key={k}><td>{a.tipo}</td><td><code>{a.chave}</code></td><td><Situacao s={a.estado} /></td>
                <td><code>{(a.correlation_id ?? '').slice(0, 13)}</code></td><td>{new Date(a.em).toLocaleString('pt-BR')}</td></tr>)}</tbody></table>}
          </td></tr>}
        </>)}</tbody></table>
    </>
  )
}

export function SaneamentoCadastral() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const [sistemas, setSistemas] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [f, setF] = useState<any | null>(null)
  const [dec, setDec] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>('/cadastros/saneamento').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => {
    carregar()
    api<any>('/cadastros/parceiros').then(r => setParceiros(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setParceiros([]))
    api<any>('/integracoes/sistemas').then(r => setSistemas(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setSistemas([]))
  }, [carregar])
  const exec = async (fn: () => Promise<unknown>, msg: string) => { try { setErro(''); setOk(''); await fn(); setOk(msg); carregar(); return true } catch (e: any) { setErro(e.message); return false } }
  return (
    <>
      <div className="topo"><h1>Saneamento cadastral multissistema</h1>
        {pode('CAD_PARCEIROS', 'alterar') && <button className="primario" onClick={() => setF({ tipo: 'VINCULO_EXTERNO', parceiro_id: parceiros[0]?.id, justificativa: '', alteracoes: {} })}>Nova proposta</button>}</div>
      <p className="muted">Nunca se unifica só pelo nome: vínculo externo exige o mesmo CPF/CNPJ; duplicado exige a mesma raiz de CNPJ e e-mail ou telefone iguais. Toda proposta é aprovada por outra pessoa e o histórico guarda os valores anteriores.</p>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}
      <table><thead><tr><th>Tipo</th><th>Parceiro</th><th>Detalhe</th><th>Justificativa</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(x => <tr key={x.id}><td>{rotuloCodigo(x.tipo)}</td><td>{x.parceiro}</td>
          <td>{x.tipo === 'VINCULO_EXTERNO' ? `sistema ${x.sistema_id}, ID ${x.id_externo}` : x.tipo === 'INATIVAR_DUPLICADO' ? `duplicado de ${x.principal}` :
            Object.entries(x.alteracoes).map(([k, v]: any) => `${k}: ${v.anterior ?? '—'} → ${v.novo}`).join(' · ')}</td>
          <td>{x.justificativa}<div className="muted">{x.solicitante} — {dataBR(x.criada_em)}</div></td>
          <td><Situacao s={x.status} />{x.parecer && <div className="muted">{x.decidido_por}: {x.parecer}</div>}</td>
          <td>{x.status === 'PROPOSTA' && pode('CAD_PARCEIROS', 'alterar') && <button onClick={() => setDec({ x, aprovar: true, parecer: '' })}>Decidir</button>}</td></tr>)}</tbody></table>
      {f && <Modal titulo="Proposta de saneamento" onFechar={() => setF(null)}>
        <label>Tipo<select value={f.tipo} onChange={e => setF({ ...f, tipo: e.target.value })}>
          <option value="VINCULO_EXTERNO">Vínculo com registro de sistema externo</option><option value="ALTERACAO">Alteração de dados mestres</option>
          <option value="INATIVAR_DUPLICADO">Inativar duplicado</option></select></label>
        <label>Parceiro<select value={f.parceiro_id} onChange={e => setF({ ...f, parceiro_id: Number(e.target.value) })}>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome} ({p.cpf_cnpj})</option>)}</select></label>
        {f.tipo === 'VINCULO_EXTERNO' && <>
          <label>Sistema externo<select value={f.sistema_id ?? ''} onChange={e => setF({ ...f, sistema_id: Number(e.target.value) || null })}><option value="">—</option>
            {sistemas.map(s => <option key={s.id} value={s.id}>{s.nome}</option>)}</select></label>
          <label>ID no sistema externo<input value={f.id_externo ?? ''} onChange={e => setF({ ...f, id_externo: e.target.value })} /></label>
          <label>CPF/CNPJ do registro externo<input value={f.documento_externo ?? ''} onChange={e => setF({ ...f, documento_externo: e.target.value })} /></label></>}
        {f.tipo === 'INATIVAR_DUPLICADO' && <label>Cadastro principal<select value={f.principal_id ?? ''} onChange={e => setF({ ...f, principal_id: Number(e.target.value) || null })}><option value="">—</option>
          {parceiros.filter(p => p.id !== f.parceiro_id).map(p => <option key={p.id} value={p.id}>{p.nome} ({p.cpf_cnpj})</option>)}</select></label>}
        {f.tipo === 'ALTERACAO' && ['nome', 'email', 'telefone', 'logradouro', 'numero', 'bairro', 'cidade', 'uf', 'cep'].map(c => <label key={c}>{rotuloCodigo(c)} (novo)
          <input value={f.alteracoes[c] ?? ''} onChange={e => { const a = { ...f.alteracoes }; if (e.target.value) a[c] = e.target.value; else delete a[c]; setF({ ...f, alteracoes: a }) }} /></label>)}
        <label>Justificativa (15+ caracteres)<textarea rows={2} value={f.justificativa} onChange={e => setF({ ...f, justificativa: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api('/cadastros/saneamento', { body: f }), 'Proposta registrada.')) setF(null) }}>Propor</button></div>
      </Modal>}
      {dec && <Modal titulo="Decidir proposta" onFechar={() => setDec(null)} estreito>
        <label className="check"><input type="radio" checked={dec.aprovar} onChange={() => setDec({ ...dec, aprovar: true })} />Aprovar</label>
        <label className="check"><input type="radio" checked={!dec.aprovar} onChange={() => setDec({ ...dec, aprovar: false })} />Recusar</label>
        <label>Parecer<textarea rows={2} value={dec.parecer} onChange={e => setDec({ ...dec, parecer: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`/cadastros/saneamento/${dec.x.id}/decidir`, { body: { aprovar: dec.aprovar, parecer: dec.parecer } }), 'Decidido.')) setDec(null) }}>Confirmar</button></div>
      </Modal>}
    </>
  )
}
