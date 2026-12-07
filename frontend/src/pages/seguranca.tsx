import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, dataBR, documento } from '../api'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'

// ---- Coligadas --------------------------------------------------------------

export function Coligadas() {
  const [lista, setLista] = useState<any[]>([])
  const [ed, setEd] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [criada, setCriada] = useState('')  // razão social da coligada recém-criada: próximo passo é a matriz em Filiais
  const carregar = useCallback(() => { api('/coligadas').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar() }, [carregar])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const corpo = { ...ed, codigo: Number(ed.codigo) }
      if (ed.id) await api(`/coligadas/${ed.id}`, { method: 'PUT', body: corpo })
      else { await api('/coligadas', { body: corpo }); setCriada(ed.razao_social) }
      setEd(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Coligadas (empresas)</h1>
        <button className="primario" onClick={() => { setErro(''); setCriada(''); setEd({ codigo: '', razao_social: '', cnpj: '', ativa: true }) }}>Nova coligada</button></div>
      {erro && !ed && <div className="erro">{erro}</div>}
      {criada && !ed && <div className="ok" role="status">Coligada “{criada}” criada. Próximo passo: cadastrar a matriz em{' '}
        <Link to="/config/filiais">Filiais</Link> — ao escolher a coligada, o CNPJ e a razão social já vêm preenchidos.</div>}
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Razão social</th><th>CNPJ</th><th>Ativa</th></tr></thead>
        <tbody>{lista.map(c => (<tr key={c.id} className="clicavel" onClick={() => { setErro(''); setEd({ ...c }) }}>
          <td>{c.codigo}</td><td>{c.razao_social}</td><td>{documento(c.cnpj)}</td><td>{c.ativa ? 'Sim' : 'Não'}</td></tr>))}</tbody>
      </table></div>
      {ed && (
        <Modal titulo={ed.id ? 'Editar coligada' : 'Nova coligada'} estreito onFechar={() => setEd(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar} className="form">
            <label className="span1">Código<input type="number" required value={ed.codigo} onChange={e => setEd({ ...ed, codigo: e.target.value })} /></label>
            <label className="span3">CNPJ<input required value={ed.cnpj} onChange={e => setEd({ ...ed, cnpj: e.target.value })} /></label>
            <label className="span4">Razão social<input required value={ed.razao_social} onChange={e => setEd({ ...ed, razao_social: e.target.value })} /></label>
            <label className="span4">Nome fantasia<input value={ed.nome_fantasia ?? ''} onChange={e => setEd({ ...ed, nome_fantasia: e.target.value })} /></label>
            <label className="span4 check"><input type="checkbox" checked={ed.ativa} onChange={e => setEd({ ...ed, ativa: e.target.checked })} />Ativa</label>
            <div className="span4 botoes"><button type="button" onClick={() => setEd(null)}>Cancelar</button><button className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

// ---- Usuários e acessos -----------------------------------------------------

export function Usuarios() {
  const [lista, setLista] = useState<any[]>([])
  const [ed, setEd] = useState<any | null>(null)
  const [acessos, setAcessos] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api('/usuarios').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar() }, [carregar])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      if (ed.id) await api(`/usuarios/${ed.id}`, { method: 'PUT', body: ed })
      else await api('/usuarios', { body: ed })
      setEd(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const desbloquear = async (id: number) => { await api(`/usuarios/${id}/desbloquear`, { method: 'POST' }); carregar() }
  return (
    <>
      <div className="topo"><h1>Usuários e acessos</h1>
        <button className="primario" onClick={() => { setErro(''); setEd({ nome: '', email: '', senha: '', ativo: true, admin: false, trocar_senha: true }) }}>Novo usuário</button></div>
      {erro && !ed && !acessos && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nome</th><th>E-mail</th><th>Admin</th><th>Ativo</th><th>Último acesso</th><th /></tr></thead>
        <tbody>{lista.map(u => (
          <tr key={u.id}><td className="clicavel" onClick={() => { setErro(''); setEd({ ...u, senha: '' }) }}>{u.nome}</td>
            <td>{u.email}</td><td>{u.admin ? 'Sim' : 'Não'}</td><td>{u.ativo ? 'Sim' : 'Não'}</td><td>{dataBR(u.ultimo_acesso)}</td>
            <td className="acoes">
              {!u.admin && <button className="pequeno" onClick={() => abrirAcessos(u, setAcessos, setErro)}>Acessos</button>}
              {u.bloqueado_ate && <button className="pequeno" onClick={() => desbloquear(u.id)}>Desbloquear</button>}</td></tr>
        ))}</tbody>
      </table></div>
      {ed && (
        <Modal titulo={ed.id ? 'Editar usuário' : 'Novo usuário'} onFechar={() => setEd(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <div className="form">
              <label className="span2">Nome<input required value={ed.nome} onChange={e => setEd({ ...ed, nome: e.target.value })} /></label>
              <label className="span2">E-mail<input type="email" required value={ed.email} onChange={e => setEd({ ...ed, email: e.target.value })} /></label>
              <label className="span2">{ed.id ? 'Nova senha (vazio = manter)' : 'Senha inicial'}<input type="password" value={ed.senha ?? ''} onChange={e => setEd({ ...ed, senha: e.target.value })} /></label>
              <label className="span1">Acesso de<input type="date" value={ed.acesso_inicio ?? ''} onChange={e => setEd({ ...ed, acesso_inicio: e.target.value || null })} /></label>
              <label className="span1">até<input type="date" value={ed.acesso_fim ?? ''} onChange={e => setEd({ ...ed, acesso_fim: e.target.value || null })} /></label>
              <label className="span1 check"><input type="checkbox" checked={ed.ativo} onChange={e => setEd({ ...ed, ativo: e.target.checked })} />Ativo</label>
              <label className="span1 check"><input type="checkbox" checked={ed.admin} onChange={e => setEd({ ...ed, admin: e.target.checked })} />Administrador</label>
              <label className="span2 check"><input type="checkbox" checked={ed.trocar_senha} onChange={e => setEd({ ...ed, trocar_senha: e.target.checked })} />Trocar senha no próximo acesso</label>
            </div>
            <div className="botoes"><button type="button" onClick={() => setEd(null)}>Cancelar</button><button className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
      {acessos && <EditorAcessos dados={acessos} onFechar={() => setAcessos(null)} onErro={setErro} />}
    </>
  )
}

async function abrirAcessos(u: any, setAcessos: (v: any) => void, setErro: (v: string) => void) {
  try {
    const [atual, coligadas, perfis, filiais] = await Promise.all([
      api(`/usuarios/${u.id}/acessos`), api('/coligadas'), api('/perfis'), api('/filiais')])
    // atual.filiais = IDs já permitidos; filiais = objetos de filial para montar os chips
    setAcessos({ usuario: u, acessos: atual.acessos, selecionadas: atual.filiais, coligadas, perfis, filiais })
  } catch (e: any) { setErro(e.message) }
}

const SISTEMAS = ['CADASTROS', 'COMERCIAL', 'COMPRAS', 'ESTOQUE', 'FISCAL', 'FINANCEIRO', 'CONTABIL', 'PATRIMONIO', 'RH', 'GLOBAIS']

function EditorAcessos({ dados, onFechar, onErro }: { dados: any; onFechar: () => void; onErro: (v: string) => void }) {
  const [acessos, setAcessos] = useState<any[]>(dados.acessos)
  const [filiais, setFiliais] = useState<number[]>(dados.selecionadas)
  const addLinha = () => setAcessos([...acessos, { coligada_id: dados.coligadas[0]?.id, sistema: 'FINANCEIRO', perfil_id: null, supervisor: false }])
  const set = (i: number, k: string, v: any) => setAcessos(acessos.map((a, j) => (j === i ? { ...a, [k]: v } : a)))
  const salvar = async () => {
    try {
      await api(`/usuarios/${dados.usuario.id}/acessos`, { method: 'PUT', body: {
        acessos: acessos.map(a => ({ ...a, perfil_id: a.perfil_id ? Number(a.perfil_id) : null })), filiais } })
      onFechar()
    } catch (e: any) { onErro(e.message) }
  }
  return (
    <Modal titulo={`Acessos de ${dados.usuario.nome}`} onFechar={onFechar}>
      <p className="muted">Cada linha dá acesso a um sistema numa coligada, por um perfil e/ou como supervisor.</p>
      <div className="tabela"><table>
        <thead><tr><th>Coligada</th><th>Sistema</th><th>Perfil</th><th>Supervisor</th><th /></tr></thead>
        <tbody>{acessos.map((a, i) => (
          <tr key={i}>
            <td><select value={a.coligada_id} onChange={e => set(i, 'coligada_id', Number(e.target.value))}>
              {dados.coligadas.map((c: any) => <option key={c.id} value={c.id}>{c.codigo} - {c.razao_social}</option>)}</select></td>
            <td><select value={a.sistema} onChange={e => set(i, 'sistema', e.target.value)}>{SISTEMAS.map(s => <option key={s}>{s}</option>)}</select></td>
            <td><select value={a.perfil_id ?? ''} onChange={e => set(i, 'perfil_id', e.target.value || null)}>
              <option value="">(sem perfil)</option>
              {dados.perfis.filter((p: any) => p.sistema === a.sistema).map((p: any) => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></td>
            <td><input type="checkbox" checked={a.supervisor} onChange={e => set(i, 'supervisor', e.target.checked)} /></td>
            <td className="acoes"><button className="pequeno perigo" onClick={() => setAcessos(acessos.filter((_, j) => j !== i))}>×</button></td></tr>
        ))}</tbody>
      </table></div>
      <button style={{ marginTop: 8 }} onClick={addLinha}>+ Linha de acesso</button>
      <div className="card" style={{ marginTop: 12 }}>
        <strong>Filiais permitidas</strong> <span className="muted">(nenhuma marcada = todas as filiais das coligadas liberadas)</span>
        <div className="chips">{dados.filiais.map((f: any) => (
          <button key={f.id} className={`chip${filiais.includes(f.id) ? ' on' : ''}`}
            onClick={() => setFiliais(filiais.includes(f.id) ? filiais.filter(x => x !== f.id) : [...filiais, f.id])}>{f.codigo} - {f.razao_social}</button>))}</div>
      </div>
      <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={salvar}>Salvar acessos</button></div>
    </Modal>
  )
}

// ---- Perfis -----------------------------------------------------------------

export function Perfis() {
  const [lista, setLista] = useState<any[]>([])
  const [recursos, setRecursos] = useState<any>({ sistemas: {}, recursos: [] })
  const [ed, setEd] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api('/perfis').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar(); api('/seguranca/recursos').then(setRecursos) }, [carregar])

  const recursosDoSistema = (sistema: string) => recursos.recursos.filter((r: any) => r.sistema === sistema)
  const acoesDe = (recurso: string): string[] => (ed.permissoes.find((p: any) => p.recurso === recurso)?.acoes ?? [])
  const toggle = (recurso: string, acao: string) => {
    const atual = ed.permissoes.find((p: any) => p.recurso === recurso)
    let perms = ed.permissoes
    if (!atual) perms = [...perms, { recurso, acoes: [acao] }]
    else {
      const acoes = atual.acoes.includes(acao) ? atual.acoes.filter((a: string) => a !== acao) : [...atual.acoes, acao]
      perms = acoes.length ? perms.map((p: any) => (p.recurso === recurso ? { ...p, acoes } : p)) : perms.filter((p: any) => p.recurso !== recurso)
    }
    setEd({ ...ed, permissoes: perms })
  }
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      if (ed.id) await api(`/perfis/${ed.id}`, { method: 'PUT', body: ed })
      else await api('/perfis', { body: ed })
      setEd(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const excluir = async () => {
    if (!(await confirmar('Excluir perfil?'))) return
    try { await api(`/perfis/${ed.id}`, { method: 'DELETE' }); setEd(null); carregar() } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Perfis de acesso</h1>
        <button className="primario" onClick={() => { setErro(''); setEd({ sistema: 'FINANCEIRO', codigo: '', nome: '', ativo: true, permissoes: [] }) }}>Novo perfil</button></div>
      {erro && !ed && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Sistema</th><th>Código</th><th>Nome</th><th className="num">Recursos</th></tr></thead>
        <tbody>{lista.map(p => (<tr key={p.id} className="clicavel" onClick={() => { setErro(''); setEd({ ...p }) }}>
          <td>{p.sistema}</td><td>{p.codigo}</td><td>{p.nome}</td><td className="num">{p.permissoes.length}</td></tr>))}</tbody>
      </table></div>
      {ed && (
        <Modal titulo={ed.id ? 'Editar perfil' : 'Novo perfil'} onFechar={() => setEd(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <div className="form">
              <label className="span1">Sistema<select value={ed.sistema} disabled={!!ed.id} onChange={e => setEd({ ...ed, sistema: e.target.value, permissoes: [] })}>
                {Object.entries(recursos.sistemas).map(([k, v]) => <option key={k} value={k}>{v as string}</option>)}</select></label>
              <label className="span1">Código<input required value={ed.codigo} onChange={e => setEd({ ...ed, codigo: e.target.value })} /></label>
              <label className="span2">Nome<input required value={ed.nome} onChange={e => setEd({ ...ed, nome: e.target.value })} /></label>
            </div>
            <div className="tabela" style={{ marginTop: 12 }}><table>
              <thead><tr><th>Recurso</th><th>Ações</th></tr></thead>
              <tbody>{recursosDoSistema(ed.sistema).map((r: any) => (
                <tr key={r.recurso}><td>{r.descricao}</td><td><div className="chips">{r.acoes.map((a: string) => (
                  <button type="button" key={a} className={`chip${acoesDe(r.recurso).includes(a) ? ' on' : ''}`} onClick={() => toggle(r.recurso, a)}>{a}</button>))}</div></td></tr>
              ))}</tbody>
            </table></div>
            <div className="botoes">
              {ed.id && <button type="button" className="perigo" onClick={excluir}>Excluir</button>}
              <button type="button" onClick={() => setEd(null)}>Cancelar</button><button type="submit" className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

// ---- Política de senhas -----------------------------------------------------

const CAMPOS_POL: [string, string, 'number' | 'checkbox'][] = [
  ['tamanho_minimo', 'Tamanho mínimo', 'number'], ['exige_maiuscula', 'Exige maiúscula', 'checkbox'],
  ['exige_minuscula', 'Exige minúscula', 'checkbox'], ['exige_numero', 'Exige número', 'checkbox'],
  ['exige_especial', 'Exige caractere especial', 'checkbox'], ['validade_dias', 'Validade (dias, 0 = não expira)', 'number'],
  ['historico', 'Senhas anteriores bloqueadas', 'number'], ['tentativas', 'Tentativas antes de bloquear', 'number'],
  ['bloqueio_minutos', 'Minutos de bloqueio', 'number'], ['sessao_minutos', 'Duração da sessão (min)', 'number'],
  ['inatividade_minutos', 'Inatividade até expirar (min, 0 = nunca)', 'number'],
]

export function Politica() {
  const [p, setP] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  useEffect(() => { api('/seguranca/politica').then(setP).catch(e => setErro(e.message)) }, [])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setMsg(''); setErro('')
    const corpo = { ...p }
    CAMPOS_POL.forEach(([k, , t]) => { if (t === 'number') corpo[k] = Number(corpo[k]) })
    try { await api('/seguranca/politica', { method: 'PUT', body: corpo }); setMsg('Política salva.') } catch (e: any) { setErro(e.message) }
  }
  if (!p) return <div className="topo"><h1>Política de senhas</h1></div>
  return (
    <>
      <div className="topo"><h1>Política de senhas e sessão</h1></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="ok">{msg}</div>}
      <form className="card form" style={{ maxWidth: 680 }} onSubmit={salvar}>
        {CAMPOS_POL.map(([k, label, t]) => t === 'checkbox' ? (
          <label key={k} className="span2 check"><input type="checkbox" checked={!!p[k]} onChange={e => setP({ ...p, [k]: e.target.checked })} />{label}</label>
        ) : (
          <label key={k} className="span2">{label}<input type="number" value={p[k]} onChange={e => setP({ ...p, [k]: e.target.value })} /></label>
        ))}
        <div className="span4 botoes"><button className="primario">Salvar</button></div>
      </form>
    </>
  )
}

// ---- Sessões e auditoria ----------------------------------------------------

export function Sessoes() {
  const [lista, setLista] = useState<any[]>([])
  const carregar = useCallback(() => { api('/seguranca/sessoes').then(setLista) }, [])
  useEffect(() => { carregar() }, [carregar])
  const derrubar = async (id: number) => { await api(`/seguranca/sessoes/${id}`, { method: 'DELETE' }); carregar() }
  return (
    <>
      <div className="topo"><h1>Usuários conectados</h1><button onClick={carregar}>Atualizar</button></div>
      <div className="tabela"><table>
        <thead><tr><th>Usuário</th><th>E-mail</th><th>IP</th><th>Início</th><th>Último uso</th><th>Expira</th><th /></tr></thead>
        <tbody>{lista.map(s => (<tr key={s.id}><td>{s.usuario}</td><td>{s.email}</td><td>{s.ip}</td>
          <td>{dataBR(s.inicio)}</td><td>{dataBR(s.ultimo_uso)}</td><td>{dataBR(s.expira_em)}</td>
          <td className="acoes"><button className="pequeno perigo" onClick={() => derrubar(s.id)}>Encerrar</button></td></tr>))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Ninguém conectado.</div>}</div>
    </>
  )
}

export function Auditoria() {
  const [aba, setAba] = useState<'acessos' | 'alteracoes'>('acessos')
  const [linhas, setLinhas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ usuario: '', tabela: '' })
  useEffect(() => {
    if (aba === 'acessos') api(`/seguranca/auditoria?${filtro.usuario ? `usuario=${filtro.usuario}` : ''}`).then(setLinhas)
    else api(`/seguranca/alteracoes?${filtro.tabela ? `tabela=${filtro.tabela}` : ''}`).then(setLinhas)
  }, [aba, filtro])
  return (
    <>
      <div className="topo"><h1>Auditoria</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button className={aba === 'acessos' ? 'primario' : ''} onClick={() => { setLinhas([]); setAba('acessos') }}>Acessos</button>
          <button className={aba === 'alteracoes' ? 'primario' : ''} onClick={() => { setLinhas([]); setAba('alteracoes') }}>Alterações de dados</button>
        </div>
      </div>
      {aba === 'acessos' ? (
        <>
          <div className="filtros"><label>Usuário<input value={filtro.usuario} onChange={e => setFiltro({ ...filtro, usuario: e.target.value })} /></label></div>
          <div className="tabela"><table>
            <thead><tr><th>Data/hora</th><th>Usuário</th><th>IP</th><th>Método</th><th>Rota</th><th className="num">Status</th><th>Detalhe</th></tr></thead>
            <tbody>{linhas.map((a, i) => (<tr key={i}><td>{dataBR(a.data_hora)} {String(a.data_hora).slice(11, 19)}</td>
              <td>{a.usuario}</td><td>{a.ip}</td><td>{a.metodo}</td><td>{a.rota}</td><td className="num">{a.status}</td><td>{a.detalhe}</td></tr>))}</tbody>
          </table></div>
        </>
      ) : (
        <>
          <div className="filtros"><label>Tabela<input value={filtro.tabela} onChange={e => setFiltro({ ...filtro, tabela: e.target.value })} /></label></div>
          <div className="tabela"><table>
            <thead><tr><th>Data/hora</th><th>Usuário</th><th>Tabela</th><th>Registro</th><th>Operação</th><th>Campo</th><th>Antes</th><th>Depois</th></tr></thead>
            <tbody>{linhas.map((a, i) => (<tr key={i}><td>{dataBR(a.data_hora)} {String(a.data_hora).slice(11, 19)}</td>
              <td>{a.usuario}</td><td>{a.tabela}</td><td>{a.registro_id}</td><td>{a.operacao}</td><td>{a.campo}</td>
              <td>{a.antes}</td><td>{a.depois}</td></tr>))}</tbody>
          </table></div>
        </>
      )}
    </>
  )
}

// ---- Vigilância e logs (claude-2 — 07/12/2026) -------------------------------------------------------------------
// Toda requisição registrada (quem, IP, rota, situação, tempo), erros inesperados com rastro, IPs bloqueados por
// enxurrada ou varredura (com liberação e bloqueio manual). Quem alterou cada dado: aba "Alterações" da Auditoria.

const MOTIVO_BLOQUEIO: Record<string, string> = { ENXURRADA: 'Enxurrada de requisições', VARREDURA: 'Varredura (acessos negados)', MANUAL: 'Manual' }
const hora = (v: string) => `${dataBR(v)} ${String(v).slice(11, 19)}`

export function VigilanciaLogs() {
  const [aba, setAba] = useState<'resumo' | 'requisicoes' | 'erros' | 'bloqueios'>('resumo')
  const [resumo, setResumo] = useState<any>(null)
  const [linhas, setLinhas] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ usuario: '', metodo: '', codigo: '', rota: '', ativos: true })
  const [aberto, setAberto] = useState<any>(null)
  const [novo, setNovo] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const carregar = useCallback(() => {
    setErro('')
    const q = (o: Record<string, any>) => new URLSearchParams(Object.entries(o).filter(([, v]) => v !== '' && v !== false).map(([k, v]) => [k, String(v)])).toString()
    if (aba === 'resumo') api('/seguranca/vigilancia/resumo').then(setResumo).catch(e => setErro(e.message))
    else if (aba === 'requisicoes') api(`/seguranca/auditoria?${q({ usuario: filtro.usuario, metodo: filtro.metodo })}`).then(setLinhas).catch(e => setErro(e.message))
    else if (aba === 'erros') api(`/seguranca/erros?${q({ codigo: filtro.codigo, rota: filtro.rota })}`).then(setLinhas).catch(e => setErro(e.message))
    else api(`/seguranca/bloqueios?${q({ ativos: filtro.ativos })}`).then(setLinhas).catch(e => setErro(e.message))
  }, [aba, filtro])
  useEffect(carregar, [carregar])
  const trocar = (a: typeof aba) => { setLinhas([]); setOk(''); setAba(a) }
  const liberar = async (b: any) => {
    if (!(await confirmar(`Liberar o IP ${b.ip}? Ele volta a acessar o sistema na hora.`))) return
    try { await api(`/seguranca/bloqueios/${b.id}/liberar`, { method: 'POST' }); setOk(`IP ${b.ip} liberado.`); carregar() } catch (e: any) { setErro(e.message) }
  }
  const bloquear = async () => {
    try {
      await api('/seguranca/bloqueios', { method: 'POST', body: { ip: novo.ip.trim(), minutos: Number(novo.minutos), motivo: novo.motivo } })
      setNovo(null); setOk('IP bloqueado.'); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Vigilância e logs</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          {([['resumo', 'Resumo'], ['requisicoes', 'Requisições'], ['erros', 'Erros do sistema'], ['bloqueios', 'IPs bloqueados']] as const).map(([k, t]) =>
            <button key={k} className={aba === k ? 'primario' : ''} onClick={() => trocar(k)}>{t}</button>)}
        </div>
      </div>
      <p className="muted">Toda chamada ao sistema fica registrada: quem fez, de qual IP, em qual tela/rota, se deu certo ou errado e em
        quanto tempo. Quem alterou cada dado (valor antes e depois) está em <Link to="/seguranca/auditoria">Auditoria → Alterações de dados</Link>.
        IP que faz requisições demais ou erra acessos em sequência é bloqueado por alguns minutos, vira incidente de segurança e os
        administradores são avisados.</p>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      {aba === 'resumo' && resumo && <>
        <div className="cards">
          {[['Requisições (24 h)', resumo.requisicoes], ['Deram certo', resumo.sucesso], ['Negadas ou recusadas', resumo.negadas],
            ['Erros do sistema', resumo.erros], ['IPs bloqueados agora', resumo.bloqueios_ativos]].map(([r, v]) =>
            <div key={r} className={`card kpi${(r === 'Erros do sistema' || r === 'IPs bloqueados agora') && v ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{v}</div></div>)}
        </div>
        <h3>IPs que mais chamaram (24 h)</h3>
        <div className="tabela"><table><thead><tr><th>IP</th><th className="num">Requisições</th></tr></thead>
          <tbody>{resumo.mais_ativos.map((x: any) => <tr key={x.ip}><td>{x.ip}</td><td className="num">{x.requisicoes}</td></tr>)}</tbody></table></div>
        <h3>Limites em uso</h3>
        <p className="muted">{resumo.limites.ativa ? 'Vigilância ligada' : 'Vigilância DESLIGADA'} · por IP: {resumo.limites.por_segundo} por
          segundo ou {resumo.limites.por_minuto} por minuto · varredura: {resumo.limites.varredura} acessos negados por minuto ·
          bloqueio de {resumo.limites.bloqueio_min} min · alerta de volume total acima de {resumo.limites.global_por_segundo} por segundo.
          Um ataque de milhões de requisições por segundo (DDoS) precisa ser barrado antes do servidor, na borda (Cloudflare/WAF);
          aqui ele é detectado e avisado.</p>
      </>}
      {aba === 'requisicoes' && <>
        <div className="filtros"><label>Usuário<input value={filtro.usuario} onChange={e => setFiltro({ ...filtro, usuario: e.target.value })} /></label>
          <label>Método<select value={filtro.metodo} onChange={e => setFiltro({ ...filtro, metodo: e.target.value })}>
            <option value="">Todos</option>{['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'LOGIN'].map(m => <option key={m}>{m}</option>)}</select></label></div>
        <div className="tabela"><table>
          <thead><tr><th>Data/hora</th><th>Usuário</th><th>IP</th><th>Método</th><th>Rota</th><th className="num">Situação</th><th className="num">Tempo (ms)</th></tr></thead>
          <tbody>{linhas.map((a, i) => <tr key={i}><td>{hora(a.data_hora)}</td><td>{a.usuario ?? '—'}</td><td>{a.ip}</td><td>{a.metodo}</td>
            <td style={{ whiteSpace: 'normal', wordBreak: 'break-all' }}>{a.rota}</td>
            <td className={`num${a.status >= 500 ? ' vencido' : ''}`}>{a.status}</td><td className="num">{a.duracao_ms}</td></tr>)}</tbody>
        </table>{!linhas.length && <div className="vazio">Nada registrado com esse filtro.</div>}</div>
      </>}
      {aba === 'erros' && <>
        <div className="filtros"><label>Código do erro<input value={filtro.codigo} placeholder="E-…" onChange={e => setFiltro({ ...filtro, codigo: e.target.value })} /></label>
          <label>Rota<input value={filtro.rota} onChange={e => setFiltro({ ...filtro, rota: e.target.value })} /></label></div>
        <div className="tabela"><table>
          <thead><tr><th>Data/hora</th><th>Código</th><th>Usuário</th><th>Rota</th><th>Erro</th></tr></thead>
          <tbody>{linhas.map(e => <tr key={e.id} className="clicavel" onClick={() => setAberto(e)}><td>{hora(e.data_hora)}</td><td>{e.codigo}</td>
            <td>{e.usuario ?? '—'}</td><td>{e.metodo} {e.rota}</td><td style={{ whiteSpace: 'normal' }}>{e.tipo.split('.').pop()}: {e.mensagem}</td></tr>)}</tbody>
        </table>{!linhas.length && <div className="vazio">Nenhum erro inesperado registrado.</div>}</div>
      </>}
      {aba === 'bloqueios' && <>
        <div className="filtros"><label className="check"><input type="checkbox" checked={filtro.ativos} onChange={e => setFiltro({ ...filtro, ativos: e.target.checked })} /> Só os ativos</label>
          <button className="primario" onClick={() => setNovo({ ip: '', minutos: 60, motivo: '' })}>Bloquear um IP</button></div>
        <div className="tabela"><table>
          <thead><tr><th>IP</th><th>Motivo</th><th>Desde</th><th>Até</th><th className="num">Recusadas</th><th>Incidente</th><th>Situação</th><th></th></tr></thead>
          <tbody>{linhas.map(b => <tr key={b.id}><td>{b.ip}</td><td style={{ whiteSpace: 'normal' }}>{MOTIVO_BLOQUEIO[b.motivo] ?? b.motivo}
            <div className="muted">{b.detalhe}{b.criado_por && ` · por ${b.criado_por}`}</div></td>
            <td>{hora(b.inicio)}</td><td>{hora(b.fim)}</td><td className="num">{b.recusadas}</td><td>{b.incidente ?? '—'}</td>
            <td>{b.ativo ? 'Bloqueado' : b.liberado_em ? `Liberado por ${b.liberado_por ?? '—'}` : 'Terminou'}</td>
            <td>{b.ativo && <button onClick={() => liberar(b)}>Liberar</button>}</td></tr>)}</tbody>
        </table>{!linhas.length && <div className="vazio">Nenhum IP bloqueado.</div>}</div>
      </>}
      {aberto && <Modal titulo={`Erro ${aberto.codigo}`} onFechar={() => setAberto(null)} largo>
        <p><b>{aberto.tipo}</b> em {aberto.metodo} {aberto.rota}</p>
        <p className="muted">{hora(aberto.data_hora)} · {aberto.usuario ?? 'sem usuário'} · IP {aberto.ip} · grupo {aberto.assinatura}</p>
        <p>{aberto.mensagem}</p>
        <pre style={{ whiteSpace: 'pre-wrap', fontSize: 12, maxHeight: 420, overflow: 'auto' }}>{aberto.rastro}</pre>
        <div className="botoes"><button onClick={() => setAberto(null)}>Fechar</button></div>
      </Modal>}
      {novo && <Modal titulo="Bloquear um IP" onFechar={() => setNovo(null)} estreito>
        <div className="form">
          <label className="span2">IP<input value={novo.ip} onChange={e => setNovo({ ...novo, ip: e.target.value })} /></label>
          <label>Minutos<input type="number" min={1} value={novo.minutos} onChange={e => setNovo({ ...novo, minutos: e.target.value })} /></label>
          <label className="span2">Motivo<textarea rows={2} value={novo.motivo} onChange={e => setNovo({ ...novo, motivo: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setNovo(null)}>Cancelar</button>
          <button className="primario" disabled={!novo.ip || novo.motivo.length < 5} onClick={bloquear}>Bloquear</button></div>
      </Modal>}
    </>
  )
}
