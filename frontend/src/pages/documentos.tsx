import { useEffect, useState } from 'react'
import { api, baixar, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'

const estados = ['RASCUNHO', 'EM_REVISAO', 'PUBLICADO', 'ARQUIVADO', 'EM_DESCARTE', 'DESCARTADO']
const novo = () => ({ titulo: '', tipo: 'Documento', area: '', tags: '', classificacao: 'RESTRITO', validade: '', reter_ate: hoje(365), base_retencao: '' })
const campos = ['titulo', 'tipo', 'area', 'tags', 'classificacao', 'validade', 'reter_ate', 'base_retencao']

export function Documentos() {
  const { pode, me } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [q, setQ] = useState('')
  const [estado, setEstado] = useState('')
  const [doc, setDoc] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState('Identificação')
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [motivo, setMotivo] = useState('')
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [acesso, setAcesso] = useState({ usuario_id: '', papel: 'REVISOR' })
  const [retencao, setRetencao] = useState<any>({})
  const [categoria, setCategoria] = useState('OUTRO')
  const [lote, setLote] = useState<any>(null)
  const carregar = async () => setLista(await api(`/documentos?q=${encodeURIComponent(q)}&estado=${estado}`))
  useEffect(() => { carregar().catch(e => setErro(e.message)) }, [estado])
  useEffect(() => {
    if (pode('DOC_DOCUMENTOS', 'gerenciar')) api('/documentos/usuarios-elegiveis').then(setUsuarios).catch(e => setErro(e.message))
  }, [])
  const selecionar = (d: any) => {
    setDoc(d)
    setForm(Object.fromEntries(campos.map(c => [c, d[c] ?? ''])))
    setRetencao({ reter_ate: d.reter_ate, base_retencao: d.base_retencao, legal_hold: d.legal_hold })
  }
  const executar = async (fn: () => Promise<any>) => {
    setErro(''); setOcupado(true)
    try { await fn(); await carregar() } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }
  const abrir = (id: number) => executar(async () => { selecionar(await api(`/documentos/${id}`)); setAba('Identificação'); setMotivo(''); setArquivo(null) })
  const salvar = (e: React.FormEvent) => {
    e.preventDefault()
    executar(async () => {
      selecionar(await api(`/documentos${doc?.id ? `/${doc.id}` : ''}`, { method: doc?.id ? 'PUT' : 'POST', body: { ...form, validade: form.validade || null } }))
      setAba('Arquivos e versões')
    })
  }
  const dono = doc?.papel === 'DONO'
  const editar = (dono || doc?.papel === 'EDITOR') && pode('DOC_DOCUMENTOS', 'alterar')
  const gerir = dono && pode('DOC_DOCUMENTOS', 'gerenciar')
  const revisar = (dono || doc?.papel === 'REVISOR') && pode('DOC_DOCUMENTOS', 'aprovar')
  const diferenteEditor = doc?.versoes?.[0]?.editor_id !== me.usuario.id
  const acionar = (caminho: string) => executar(async () => {
    if (motivo.trim().length < 5) throw new Error('Informe a justificativa com pelo menos 5 caracteres.')
    if (caminho === 'decisao/descartar' && !(await confirmar('Descartar definitivamente os arquivos? Hashes e histórico serão mantidos.'))) return
    selecionar(await api(`/documentos/${doc.id}/${caminho}`, { body: { motivo } }))
    setMotivo('')
  })
  return <>
    <div className="topo"><h1>Biblioteca documental</h1>{pode('DOC_DOCUMENTOS', 'incluir') && <button className="primario" onClick={() => {
      setDoc(null); setForm(novo()); setAba('Identificação'); setErro(''); setMotivo(''); setArquivo(null)
    }}>Novo documento</button>}{pode('DOC_DOCUMENTOS', 'incluir') && <button onClick={() => setLote({ tipo: 'Anexo', area: '', tags: '', classificacao: 'RESTRITO', reter_ate: hoje(365 * 5), base_retencao: '', arquivo: null, resultado: null })}>Carga em lote (ZIP)</button>}</div>
    {lote && <Modal titulo="Carga de anexos em lote" onFechar={() => { setLote(null); setErro('') }}>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <form className="form" onSubmit={e => {
        e.preventDefault(); executar(async () => {
          if (!lote.arquivo) throw new Error('Selecione o arquivo ZIP.')
          const envio = new FormData()
          for (const k of ['tipo', 'area', 'tags', 'classificacao', 'reter_ate', 'base_retencao']) envio.append(k, lote[k])
          envio.append('arquivo', lote.arquivo)
          setLote({ ...lote, resultado: await api('/documentos/lote', { form: envio }) })
        })
      }}>
        <label className="span4">Arquivo ZIP (até 50 arquivos e 50 MB)<input type="file" accept=".zip" required onChange={e => setLote({ ...lote, arquivo: e.target.files?.[0] ?? null })} /></label>
        <label className="span2">Tipo documental<input required value={lote.tipo} onChange={e => setLote({ ...lote, tipo: e.target.value })} /></label>
        <label className="span2">Área<input value={lote.area} onChange={e => setLote({ ...lote, area: e.target.value })} /></label>
        <label className="span2">Tags<input value={lote.tags} onChange={e => setLote({ ...lote, tags: e.target.value })} /></label>
        <label className="span2">Classificação<select value={lote.classificacao} onChange={e => setLote({ ...lote, classificacao: e.target.value })}><option>RESTRITO</option><option>INTERNO</option></select></label>
        <label className="span2">Guardar até<input type="date" required value={lote.reter_ate} onChange={e => setLote({ ...lote, reter_ate: e.target.value })} /></label>
        <label className="span4">Fundamento da retenção<input required minLength={5} value={lote.base_retencao} onChange={e => setLote({ ...lote, base_retencao: e.target.value })} /></label>
        <div className="span4 botoes"><button className="primario" disabled={ocupado}>Importar</button></div>
      </form>
      {lote.resultado && <><p>{lote.resultado.criados.length} documento(s) criado(s) em rascunho.</p>
        {lote.resultado.recusados.map((r: any) => <p key={r.nome} className="aviso">{r.nome}: {r.motivo}</p>)}</>}
    </Modal>}
    {erro && !form && <div className="erro" role="alert">{erro}</div>}
    <form className="filtros" onSubmit={e => { e.preventDefault(); executar(carregar) }}>
      <label>Pesquisar por título, tipo ou tag<input value={q} onChange={e => setQ(e.target.value)} /></label>
      <label>Estado<select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todos</option>{estados.map(s => <option key={s}>{s}</option>)}</select></label>
      <button disabled={ocupado}>Pesquisar</button>
    </form>
    <div className="tabela"><table><thead><tr><th>Documento</th><th>Tipo / área</th><th>Sigilo</th><th>Versão ativa</th><th>Estado</th><th>Retenção até</th><th>Ação</th></tr></thead>
      <tbody>{lista.map(d => <tr key={d.id}><td>{d.titulo}<small className="muted"> {d.tags}</small></td><td>{d.tipo} / {d.area || '—'}</td><td>{d.classificacao}</td><td>{d.versao_publicada ?? '—'}</td><td>{d.estado}</td><td>{dataBR(d.reter_ate)}{d.legal_hold ? ' · Hold' : ''}</td><td><button onClick={() => abrir(d.id)}>Abrir</button></td></tr>)}</tbody>
    </table>{lista.length === 0 && <p className="vazio">Nenhum documento neste filtro e contexto de acesso.</p>}</div>
    {form && <Modal titulo={doc ? doc.titulo : 'Novo documento'} onFechar={() => { setForm(null); setDoc(null); setErro('') }}>
      {erro && <div className="erro" role="alert">{erro}</div>}
      {doc && <><p>{doc.estado} · Proprietário #{doc.proprietario_id} · Versão atual {doc.versao_atual} · Publicada {doc.versao_publicada ?? 'nenhuma'}</p>
        <div className="botoes">{['Identificação', 'Arquivos e versões', 'Processo', 'Acessos e retenção', 'Auditoria'].map(a => <button key={a} className={a === aba ? 'primario' : ''} onClick={() => setAba(a)}>{a}</button>)}</div></>}
      {aba === 'Identificação' && <form className="form" onSubmit={salvar}>
        <label className="span4">Título<input required minLength={3} maxLength={180} value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
        <label className="span2">Tipo documental<input required minLength={2} maxLength={60} value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })} /></label>
        <label className="span2">Área proprietária<input maxLength={80} value={form.area} onChange={e => setForm({ ...form, area: e.target.value })} /></label>
        <label className="span2">Tags<input maxLength={255} value={form.tags} onChange={e => setForm({ ...form, tags: e.target.value })} /></label>
        <label className="span2">Classificação<select value={form.classificacao} onChange={e => setForm({ ...form, classificacao: e.target.value })}><option>RESTRITO</option><option>INTERNO</option></select></label>
        <label className="span2">Validade<input type="date" value={form.validade} onChange={e => setForm({ ...form, validade: e.target.value })} /></label>
        <label className="span2">Guardar até<input type="date" required value={form.reter_ate} onChange={e => setForm({ ...form, reter_ate: e.target.value })} /></label>
        <label className="span4">Fundamento da retenção<input required minLength={5} maxLength={255} value={form.base_retencao} onChange={e => setForm({ ...form, base_retencao: e.target.value })} /></label>
        <p className="span4 muted">Interno permite consulta aos usuários autorizados na mesma empresa e filial. Restrito exige acesso individual. O prazo de guarda segue a política informada pela empresa.</p>
        <div className="span4 botoes"><button className="primario" disabled={ocupado || !!(doc && (!editar || doc.estado !== 'RASCUNHO'))}>Salvar identificação</button></div>
      </form>}
      {aba === 'Arquivos e versões' && doc && <>
        {editar && ['RASCUNHO', 'PUBLICADO'].includes(doc.estado) && <form className="form" onSubmit={e => {
          e.preventDefault(); executar(async () => {
            if (!arquivo) throw new Error('Selecione o arquivo.')
            if (arquivo.size > 10 * 1024 * 1024) throw new Error('Arquivo maior que 10 MB.')
            const envio = new FormData(); envio.append('arquivo', arquivo); envio.append('motivo', motivo); envio.append('categoria', categoria)
            selecionar(await api(`/documentos/${doc.id}/versoes`, { form: envio })); setArquivo(null); setMotivo('')
          })
        }}>
          <label className="span4">Arquivo da nova versão (até 10 MB)<input type="file" required accept=".pdf,.txt,.csv,.xml,.png,.jpg,.jpeg,.docx,.xlsx" onChange={e => setArquivo(e.target.files?.[0] ?? null)} /></label>
          <label>Categoria<select value={categoria} onChange={e => setCategoria(e.target.value)}>{['OUTRO', 'CORRECAO', 'ATUALIZACAO_LEGAL', 'REVISAO_PERIODICA', 'MELHORIA'].map(c => <option key={c}>{c}</option>)}</select></label>
          <label className="span3">Motivo da versão<input required minLength={5} maxLength={255} value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
          <button className="primario" disabled={ocupado}>Enviar nova versão</button>
        </form>}
        <div className="tabela"><table><thead><tr><th>Versão / arquivo</th><th>Integridade</th><th>Revisão</th><th>Ações</th></tr></thead><tbody>{doc.versoes.map((v: any) => <tr key={v.id}>
          <td>v{v.numero} · {v.nome}<p>{v.tamanho.toLocaleString('pt-BR')} bytes · {v.mime}</p><p>{v.motivo}</p></td>
          <td style={{ maxWidth: 220, overflowWrap: 'anywhere' }}><small>SHA-256 {v.sha256}</small></td>
          <td>Editor #{v.editor_id}<p>{v.aprovado_por ? `Aprovado por #${v.aprovado_por}` : 'Sem aprovação'}</p></td>
          <td>{pode('DOC_DOCUMENTOS', 'baixar') && doc.estado !== 'DESCARTADO' && <button onClick={() => executar(() => baixar(`/documentos/${doc.id}/versoes/${v.numero}/arquivo`, { nome: v.nome }))}>Baixar</button>}</td>
        </tr>)}</tbody></table>{!doc.versoes.length && <p>Envie o primeiro arquivo para iniciar a revisão.</p>}</div>
      </>}
      {aba === 'Processo' && doc && <>
        <label>Justificativa da ação<input minLength={5} maxLength={255} value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
        <div className="botoes">
          {editar && doc.estado === 'RASCUNHO' && <button disabled={ocupado || !doc.versao_atual} onClick={() => acionar('revisar')}>Enviar à revisão</button>}
          {revisar && doc.estado === 'EM_REVISAO' && <><button disabled={ocupado || !diferenteEditor} onClick={() => acionar('decisao/publicar')}>Aprovar e publicar</button><button disabled={ocupado || !diferenteEditor} onClick={() => acionar('decisao/devolver')}>Devolver para correção</button></>}
          {gerir && doc.estado === 'PUBLICADO' && <button disabled={ocupado} onClick={() => acionar('gestao/arquivar')}>Arquivar</button>}
          {gerir && doc.estado === 'ARQUIVADO' && <button disabled={ocupado} onClick={() => acionar('gestao/solicitar-descarte')}>Solicitar descarte</button>}
          {gerir && doc.estado === 'EM_DESCARTE' && <button disabled={ocupado} onClick={() => acionar('gestao/cancelar-descarte')}>Cancelar pedido de descarte</button>}
          {revisar && doc.estado === 'EM_DESCARTE' && <button className="perigo" disabled={ocupado || doc.descarte_solicitado_por === me.usuario.id} onClick={() => acionar('decisao/descartar')}>Aprovar descarte definitivo</button>}
        </div>
        <p className="muted">Publicação e descarte exigem revisão por outra pessoa. Conceda acesso REVISOR na aba Acessos e retenção; o usuário também precisa da permissão de aprovar documentos no perfil.</p>
        <p className="muted">A aprovação interna registra o responsável pela revisão. Assinatura eletrônica com provedor externo ainda não está disponível.</p>
      </>}
      {aba === 'Acessos e retenção' && doc && <>
        <p>Guardar até {dataBR(doc.reter_ate)} · {doc.legal_hold ? 'Descarte bloqueado por legal hold' : 'Sem legal hold'} · {doc.base_retencao}</p>
        {gerir && doc.estado !== 'DESCARTADO' && <form className="form" onSubmit={e => { e.preventDefault(); executar(async () => selecionar(await api(`/documentos/${doc.id}/retencao`, { method: 'PUT', body: { ...retencao, motivo } }))) }}>
          <label className="span2">Guardar até<input type="date" required min={doc.reter_ate} value={retencao.reter_ate} onChange={e => setRetencao({ ...retencao, reter_ate: e.target.value })} /></label>
          <label className="span2">Legal hold<input type="checkbox" checked={retencao.legal_hold} onChange={e => setRetencao({ ...retencao, legal_hold: e.target.checked })} /></label>
          <label className="span4">Fundamento<input required minLength={5} maxLength={255} value={retencao.base_retencao} onChange={e => setRetencao({ ...retencao, base_retencao: e.target.value })} /></label>
          <label className="span4">Justificativa<input required minLength={5} maxLength={255} value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
          <button disabled={ocupado}>Atualizar retenção</button>
        </form>}
        <h3>Acessos individuais</h3>
        {gerir && <form className="filtros" onSubmit={e => { e.preventDefault(); executar(async () => selecionar(await api(`/documentos/${doc.id}/acessos`, { method: 'PUT', body: { ...acesso, usuario_id: Number(acesso.usuario_id) } }))) }}>
          <label>Usuário<select required value={acesso.usuario_id} onChange={e => setAcesso({ ...acesso, usuario_id: e.target.value })}><option value="">Selecione</option>{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome} (#{u.id})</option>)}</select></label>
          <label>Papel<select value={acesso.papel} onChange={e => setAcesso({ ...acesso, papel: e.target.value })}>{['LEITOR', 'EDITOR', 'REVISOR'].map(p => <option key={p}>{p}</option>)}</select></label><button disabled={ocupado}>Conceder acesso</button>
        </form>}
        {doc.acessos.map((a: any) => <p key={a.usuario_id}>Usuário #{a.usuario_id} · {a.papel} {gerir && <button onClick={() => executar(async () => { await api(`/documentos/${doc.id}/acessos/${a.usuario_id}`, { method: 'DELETE' }); selecionar(await api(`/documentos/${doc.id}`)) })}>Revogar</button>}</p>)}
      </>}
      {aba === 'Auditoria' && doc && <div className="tabela"><table><thead><tr><th>Data</th><th>Usuário</th><th>Operação</th><th>Versão / motivo</th></tr></thead><tbody>{doc.eventos.map((e: any) => <tr key={e.id}><td>{dataBR(e.data)} {e.data.slice(11, 19)} UTC</td><td>#{e.usuario_id}</td><td>{e.acao}</td><td>v{e.versao} · {e.mensagem}</td></tr>)}</tbody></table><p className="muted">Últimos 200 eventos do documento.</p></div>}
    </Modal>}
  </>
}
