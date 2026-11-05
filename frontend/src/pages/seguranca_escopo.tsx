// Escopo por registro: quais registros cada usuário ou perfil enxerga (claude-1 — fechamento)
import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'

const B = '/seguranca/escopos'

export function EscoposRegistro() {
  const [lista, setLista] = useState<any[]>([])
  const [catalogo, setCatalogo] = useState<any[]>([])
  const [perfis, setPerfis] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [form, setForm] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(B).then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => {
    carregar()
    api<any[]>(`${B}/catalogo`).then(setCatalogo).catch(() => undefined)
    api<any[]>('/perfis').then(setPerfis).catch(() => undefined)
    api<any[]>('/usuarios').then(setUsuarios).catch(() => undefined)
  }, [carregar])
  const rec = catalogo.find(c => c.recurso === form?.recurso)
  const campo = rec?.campos.find((c: any) => c.campo === form?.campo)
  const salvar = async () => {
    try {
      setErro('')
      const body = { recurso: form.recurso, campo: form.campo, perfil_id: form.alvo === 'perfil' ? Number(form.perfil_id) || null : null,
        usuario_id: form.alvo === 'usuario' ? Number(form.usuario_id) || null : null,
        valores: String(form.valores || '').split(/[,;\s]+/).filter(Boolean).map(Number), proprio_usuario: form.proprio_usuario,
        descricao: form.descricao || null, ativo: form.ativo }
      await api(form.id ? `${B}/${form.id}` : B, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const excluir = async (id: number) => {
    if (!(await confirmar('Excluir a regra de escopo?'))) return
    try { await api(`${B}/${id}`, { method: 'DELETE' }); carregar() } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Escopo por registro</h1><button className="primario" onClick={() => setForm({ recurso: catalogo[0]?.recurso ?? '', campo: catalogo[0]?.campos[0]?.campo ?? '', alvo: 'perfil', perfil_id: '', usuario_id: '', valores: '', proprio_usuario: false, descricao: '', ativo: true })}>Nova regra</button></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Sem regra, o usuário vê tudo o que o perfil libera. Com regras para um recurso, vê só os registros que alguma delas permite; fora do escopo o registro responde "não encontrado". O administrador nunca é filtrado.</p>
      <div className="tabela"><table><thead><tr><th>Recurso</th><th>Campo</th><th>Para</th><th>Valores</th><th>Descrição</th><th>Ativa</th><th /></tr></thead>
        <tbody>{lista.map(e => <tr key={e.id} className="clicavel" onClick={() => setForm({ ...e, alvo: e.perfil_id ? 'perfil' : 'usuario', perfil_id: e.perfil_id ?? '', usuario_id: e.usuario_id ?? '', valores: e.valores.join(', '), descricao: e.descricao ?? '' })}>
          <td>{e.recurso_descricao}</td><td>{e.campo_descricao}</td><td>{e.perfil ? `perfil ${e.perfil}` : `usuário ${e.usuario}`}</td>
          <td>{[e.proprio_usuario && 'próprio usuário', e.valores.length > 0 && e.valores.join(', ')].filter(Boolean).join(' + ')}</td><td>{e.descricao}</td><td>{e.ativo ? 'sim' : 'não'}</td>
          <td><button className="pequeno perigo" onClick={ev => { ev.stopPropagation(); excluir(e.id) }}>Excluir</button></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma regra: todos enxergam o que o perfil libera.</div>}</div>
      {form && <Modal titulo={form.id ? 'Regra de escopo' : 'Nova regra de escopo'} onFechar={() => setForm(null)}>
        <div className="form">
          <label className="span2">Recurso<select value={form.recurso} onChange={e => { const r = catalogo.find(c => c.recurso === e.target.value); setForm({ ...form, recurso: e.target.value, campo: r?.campos[0]?.campo ?? '' }) }}>{catalogo.map(c => <option key={c.recurso} value={c.recurso}>{c.descricao}</option>)}</select></label>
          <label className="span2">Campo<select value={form.campo} onChange={e => setForm({ ...form, campo: e.target.value })}>{rec?.campos.map((c: any) => <option key={c.campo} value={c.campo}>{c.descricao}</option>)}</select></label>
          <label>Aplica a<select value={form.alvo} onChange={e => setForm({ ...form, alvo: e.target.value })}><option value="perfil">Perfil</option><option value="usuario">Usuário</option></select></label>
          {form.alvo === 'perfil'
            ? <label className="span3">Perfil<select value={form.perfil_id} onChange={e => setForm({ ...form, perfil_id: e.target.value })}><option value="">Selecione…</option>{perfis.map(p => <option key={p.id} value={p.id}>{p.sistema} · {p.nome}</option>)}</select></label>
            : <label className="span3">Usuário<select value={form.usuario_id} onChange={e => setForm({ ...form, usuario_id: e.target.value })}><option value="">Selecione…</option>{usuarios.filter(u => !u.admin).map(u => <option key={u.id} value={u.id}>{u.nome} ({u.email})</option>)}</select></label>}
          <label className="span3">Valores permitidos (ids, separados por vírgula)<input value={form.valores} onChange={e => setForm({ ...form, valores: e.target.value })} /></label>
          {campo?.proprio_usuario && <label className="check"><input type="checkbox" checked={form.proprio_usuario} onChange={e => setForm({ ...form, proprio_usuario: e.target.checked })} /> Próprio usuário</label>}
          <label className="span3">Descrição<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.ativo} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativa</label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}
