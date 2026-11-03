import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, baixar, brl, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

// Gestão documental: modelos (ERP-0399), geração (0400), assinaturas (0401), versões (0402),
// temporalidade e descarte (0403), pesquisa e auditoria (0404) e repositório fiscal (0405).

const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${['APROVADO', 'GERADO', 'CONCLUIDO', 'EXECUTADO', 'ASSINADO', 'PERMITIDO', 'AUTORIZADA', 'AUTORIZADO', 'EM_GUARDA'].includes(s) ? 'FATURADO'
    : ['ERRO', 'RECUSADO', 'CANCELADO', 'REPROVADO', 'NEGADO', 'INATIVO', 'DESCARTADO', 'LEGAL_HOLD', 'CANCELADA'].includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
const quando = (v?: string | null) => v ? `${dataBR(v)} ${v.slice(11, 16)}` : '—'
const Hash = ({ h }: { h?: string | null }) => <small style={{ overflowWrap: 'anywhere' }}>{h ?? '—'}</small>

function useErro() {
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const executar = async (fn: () => Promise<unknown>) => {
    setErro(''); setOcupado(true)
    try { await fn() } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }
  return { erro, setErro, ocupado, executar }
}

// ---- Modelos e templates (ERP-0399) ---------------------------------------------------------------

const ENTIDADES = ['LIVRE', 'PARCEIRO', 'FUNCIONARIO', 'TITULO', 'MOVIMENTO']
const novoModelo = () => ({ codigo: '', nome: '', documento_tipo: 'CONTRATO', entidade_origem: 'PARCEIRO', tipo_saida: 'PDF', idioma: 'pt-BR',
  usar_logo: true, classificacao: 'RESTRITO', classe_id: null as number | null, corpo: '', variaveis: [{ nome: '', fonte_dado: 'parceiro.nome', obrigatorio: true, formato: 'TEXTO' }] })

export function Modelos() {
  const { pode, me } = useAuth()
  const { erro, setErro, ocupado, executar } = useErro()
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const [fontes, setFontes] = useState<any>({ fontes: {}, formatos: [] })
  const [classes, setClasses] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [aba, setAba] = useState(0)
  const [motivo, setMotivo] = useState('')
  const carregar = useCallback(() => api<any[]>(`/documentos/modelos${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message)), [estado])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => {
    api('/documentos/modelos/fontes').then(setFontes).catch(() => undefined)
    if (pode('DOC_TEMPORALIDADE')) api<any[]>('/documentos/temporalidade/classes?ativo=true').then(setClasses).catch(() => undefined)
  }, [])
  const abrir = (id: number) => executar(async () => { const m = await api(`/documentos/modelos/${id}`); setSel(m); setForm({ ...m, variaveis: m.variaveis.map((v: any) => ({ ...v })) }); setAba(0); setMotivo('') })
  const salvar = (e: React.FormEvent) => {
    e.preventDefault()
    executar(async () => {
      const corpo = Object.fromEntries(Object.keys(novoModelo()).map(k => [k, form[k]]))
      const m = await api(`/documentos/modelos${sel ? `/${sel.id}` : ''}`, { method: sel ? 'PUT' : 'POST', body: corpo })
      setSel(m); setForm({ ...m, variaveis: m.variaveis.map((v: any) => ({ ...v })) }); carregar()
    })
  }
  const acao = (caminho: string) => executar(async () => {
    if (motivo.trim().length < 5) throw new Error('Informe a justificativa (mínimo 5 caracteres).')
    const m = await api(`/documentos/modelos/${sel.id}/${caminho}`, { body: { motivo } })
    setSel(m); setForm({ ...m, variaveis: m.variaveis.map((v: any) => ({ ...v })) }); setMotivo(''); carregar()
  })
  const editavel = !sel || sel.estado === 'RASCUNHO'
  const setVar = (i: number, k: string, v: any) => setForm({ ...form, variaveis: form.variaveis.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
  const opcoesFonte = ['MANUAL', ...(fontes.fontes[form?.entidade_origem] ?? [])]
  const marcados = form ? [...new Set([...(form.corpo as string).matchAll(/\{\{\s*([a-z][a-z0-9_]*)\s*\}\}/g)].map(m => m[1]))] : []
  return <>
    <div className="topo"><h1>Modelos e templates</h1>{pode('DOC_MODELOS', 'incluir') && <button className="primario" onClick={() => { setSel(null); setForm(novoModelo()); setAba(0) }}>Novo modelo</button>}</div>
    {erro && !form && <div className="erro">{erro}</div>}
    <p className="muted">O corpo usa campos de mesclagem {'{{ nome }}'}. Cada variável indica a fonte (campo do cadastro de origem ou MANUAL), se é obrigatória e o formato. A geração usa sempre a última revisão aprovada.</p>
    <div className="filtros"><label>Estado<select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todos</option>{['RASCUNHO', 'EM_APROVACAO', 'APROVADO', 'INATIVO'].map(s => <option key={s}>{s}</option>)}</select></label></div>
    <div className="tabela"><table><thead><tr><th>Código</th><th>Modelo</th><th>Tipo / origem</th><th>Saída</th><th>Revisão</th><th>Aprovada</th><th>Estado</th><th></th></tr></thead>
      <tbody>{lista.map(m => <tr key={m.id}><td>{m.codigo}</td><td>{m.nome}</td><td>{m.documento_tipo} / {m.entidade_origem}</td><td>{m.tipo_saida}</td><td>{m.revisao}</td><td>{m.revisao_aprovada ?? '—'}</td><td><Situacao s={m.estado} /></td>
        <td><button className="pequeno" onClick={() => abrir(m.id)}>Abrir</button></td></tr>)}</tbody></table>
      {!lista.length && <p className="vazio">Nenhum modelo cadastrado.</p>}</div>
    {form && <Modal titulo={sel ? `${sel.codigo} — revisão ${sel.revisao}` : 'Novo modelo'} onFechar={() => { setForm(null); setSel(null); setErro('') }} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <div className="abas">{['Contexto', 'Identificação e corpo', 'Variáveis', 'Processo e aprovação'].map((t, i) => <button type="button" key={t} className={aba === i ? 'ativa' : ''} onClick={() => setAba(i)}>{t}</button>)}</div>
      <form onSubmit={salvar}>
        {aba === 0 && <div className="form">
          <p className="span4">Empresa: <strong>{me.coligada.nome}</strong>{sel && <> · Estado <Situacao s={sel.estado} /> · criado em {quando(sel.criado_em)} por #{sel.criado_por}</>}</p>
          <label className="span2">Tipo documental<select value={form.documento_tipo} disabled={!editavel} onChange={e => setForm({ ...form, documento_tipo: e.target.value })}>{['CONTRATO', 'RECIBO', 'DECLARACAO', 'TERMO', 'CARTA', 'PROCURACAO', 'OUTRO'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span2">Classificação da informação<select value={form.classificacao} disabled={!editavel} onChange={e => setForm({ ...form, classificacao: e.target.value })}><option>RESTRITO</option><option>INTERNO</option></select></label>
          <label className="span2">Classe de temporalidade<select value={form.classe_id ?? ''} disabled={!editavel} onChange={e => setForm({ ...form, classe_id: e.target.value ? Number(e.target.value) : null })}><option value="">Padrão (5 anos)</option>{classes.map(c => <option key={c.id} value={c.id}>{c.codigo} — {c.nome}</option>)}</select></label>
        </div>}
        {aba === 1 && <div className="form">
          <label>Código<input required pattern="[A-Za-z0-9_\-]+" maxLength={30} value={form.codigo} disabled={!editavel} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Nome do template<input required minLength={3} maxLength={120} value={form.nome} disabled={!editavel} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label>Origem dos dados<select value={form.entidade_origem} disabled={!editavel} onChange={e => setForm({ ...form, entidade_origem: e.target.value })}>{ENTIDADES.map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Tipo de saída<select value={form.tipo_saida} disabled={!editavel} onChange={e => setForm({ ...form, tipo_saida: e.target.value })}><option>PDF</option><option>TXT</option></select></label>
          <label>Idioma<select value={form.idioma} disabled={!editavel} onChange={e => setForm({ ...form, idioma: e.target.value })}>{['pt-BR', 'en-US', 'es-ES'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="check"><input type="checkbox" checked={form.usar_logo} disabled={!editavel} onChange={e => setForm({ ...form, usar_logo: e.target.checked })} /> Cabeçalho com a empresa</label>
          <label className="span4">Corpo (parágrafos separados por linha em branco)<textarea required rows={12} value={form.corpo} disabled={!editavel} onChange={e => setForm({ ...form, corpo: e.target.value })} /></label>
          <p className="span4 muted">Campos de mesclagem no corpo: {marcados.join(', ') || 'nenhum'}</p>
        </div>}
        {aba === 2 && <><div className="tabela"><table><thead><tr><th>Nome</th><th>Fonte do dado</th><th>Obrigatório</th><th>Formato</th><th></th></tr></thead>
          <tbody>{form.variaveis.map((v: any, i: number) => <tr key={i}>
            <td><input required pattern="[a-z][a-z0-9_]*" value={v.nome} disabled={!editavel} onChange={e => setVar(i, 'nome', e.target.value)} /></td>
            <td><select value={v.fonte_dado} disabled={!editavel} onChange={e => setVar(i, 'fonte_dado', e.target.value)}>{[...new Set([v.fonte_dado, ...opcoesFonte])].map(f => <option key={f}>{f}</option>)}</select></td>
            <td><input type="checkbox" checked={v.obrigatorio} disabled={!editavel} onChange={e => setVar(i, 'obrigatorio', e.target.checked)} /></td>
            <td><select value={v.formato} disabled={!editavel} onChange={e => setVar(i, 'formato', e.target.value)}>{fontes.formatos.map((f: string) => <option key={f}>{f}</option>)}</select></td>
            <td>{editavel && <button type="button" className="pequeno" onClick={() => setForm({ ...form, variaveis: form.variaveis.filter((_: any, j: number) => j !== i) })}>Remover</button>}</td></tr>)}</tbody></table></div>
          {editavel && <div className="botoes"><button type="button" onClick={() => setForm({ ...form, variaveis: [...form.variaveis, { nome: '', fonte_dado: 'MANUAL', obrigatorio: true, formato: 'TEXTO' }] })}>Adicionar variável</button>
            <button type="button" onClick={() => setForm({ ...form, variaveis: [...form.variaveis, ...marcados.filter(n => !form.variaveis.some((v: any) => v.nome === n)).map(n => ({ nome: n, fonte_dado: 'MANUAL', obrigatorio: true, formato: 'TEXTO' }))] })}>Declarar campos do corpo</button></div>}</>}
        {aba !== 3 && editavel && pode('DOC_MODELOS', sel ? 'alterar' : 'incluir') && <div className="botoes"><button className="primario" disabled={ocupado}>Salvar modelo</button></div>}
      </form>
      {aba === 3 && sel && <>
        <p>Enviado por {sel.enviado_por ? `#${sel.enviado_por}` : '—'} · aprovado por {sel.aprovado_por ? `#${sel.aprovado_por} em ${quando(sel.aprovado_em)}` : '—'} · {sel.observacao}</p>
        <label>Justificativa<input value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
        <div className="botoes" style={{ justifyContent: 'flex-start' }}>
          {sel.estado === 'RASCUNHO' && pode('DOC_MODELOS', 'alterar') && <button disabled={ocupado} onClick={() => acao('enviar')}>Enviar para aprovação</button>}
          {sel.estado === 'EM_APROVACAO' && pode('DOC_MODELOS', 'aprovar') && <><button className="primario" disabled={ocupado} onClick={() => acao('decisao/aprovar')}>Aprovar revisão</button><button disabled={ocupado} onClick={() => acao('decisao/devolver')}>Devolver</button></>}
          {sel.estado === 'APROVADO' && pode('DOC_MODELOS', 'alterar') && <button disabled={ocupado} onClick={() => acao('nova-revisao')}>Abrir nova revisão</button>}
          {sel.estado !== 'INATIVO' ? pode('DOC_MODELOS', 'alterar') && <button className="perigo" disabled={ocupado} onClick={async () => (await confirmar('Inativar o modelo?')) && acao('inativar')}>Inativar</button>
            : <button disabled={ocupado} onClick={() => acao('reativar')}>Reativar</button>}
        </div>
        <p className="muted">O aprovador precisa ser outra pessoa, diferente de quem elaborou ou enviou o modelo.</p>
        <h3>Revisões aprovadas</h3>
        <div className="tabela"><table><thead><tr><th>Revisão</th><th>Aprovada por</th><th>Em</th><th>SHA-256 da definição</th></tr></thead>
          <tbody>{sel.revisoes.map((r: any) => <tr key={r.id}><td>{r.revisao}</td><td>#{r.aprovado_por}</td><td>{quando(r.aprovado_em)}</td><td><Hash h={r.sha256} /></td></tr>)}</tbody></table></div>
      </>}
    </Modal>}
  </>
}

// ---- Geração automática (ERP-0400) ------------------------------------------------------------------

export function GeracaoDocumentos() {
  const { pode } = useAuth()
  const { erro, ocupado, executar } = useErro()
  const [modelos, setModelos] = useState<any[]>([])
  const [execucoes, setExecucoes] = useState<any[]>([])
  const [modeloId, setModeloId] = useState('')
  const [origens, setOrigens] = useState<any[]>([])
  const [busca, setBusca] = useState('')
  const [escolhidos, setEscolhidos] = useState<number[]>([])
  const [valores, setValores] = useState<Record<string, string>>({})
  const [previa, setPrevia] = useState<any>(null)
  const [detalhe, setDetalhe] = useState<any>(null)
  const modelo = modelos.find(m => String(m.id) === modeloId)
  const carregar = () => api<any[]>('/documentos/geracoes').then(setExecucoes).catch(() => undefined)
  useEffect(() => { api<any[]>('/documentos/modelos?estado=APROVADO').then(setModelos).catch(() => undefined); carregar() }, [])
  useEffect(() => {
    setEscolhidos([]); setPrevia(null); setValores({})
    if (modelo && modelo.entidade_origem !== 'LIVRE') api<any[]>(`/documentos/geracoes/origens?entidade=${modelo.entidade_origem}&q=${encodeURIComponent(busca)}`).then(setOrigens).catch(() => setOrigens([]))
    else setOrigens([])
  }, [modeloId])
  const manuais = (modelo?.variaveis ?? []).filter((v: any) => v.fonte_dado === 'MANUAL')
  const corpo = (origem?: number) => ({ modelo_id: Number(modeloId), origem_id: origem ?? null, valores })
  const pesquisar = () => modelo && api<any[]>(`/documentos/geracoes/origens?entidade=${modelo.entidade_origem}&q=${encodeURIComponent(busca)}`).then(setOrigens)
  return <>
    <div className="topo"><h1>Geração automática de documentos</h1></div>
    {erro && <div className="erro" role="alert">{erro}</div>}
    {pode('DOC_GERACAO', 'gerar') && <div className="card">
      <div className="form">
        <label className="span2">Modelo aprovado<select value={modeloId} onChange={e => setModeloId(e.target.value)}><option value="">Selecione</option>{modelos.map(m => <option key={m.id} value={m.id}>{m.codigo} — {m.nome} (rev. {m.revisao_aprovada})</option>)}</select></label>
        {modelo && modelo.entidade_origem !== 'LIVRE' && <label className="span2">Pesquisar {modelo.entidade_origem.toLowerCase()}<input value={busca} onChange={e => setBusca(e.target.value)} onKeyDown={e => e.key === 'Enter' && pesquisar()} /></label>}
        {manuais.map((v: any) => <label className="span2" key={v.nome}>{v.nome} ({v.formato}){v.obrigatorio ? ' *' : ''}<input value={valores[v.nome] ?? ''} onChange={e => setValores({ ...valores, [v.nome]: e.target.value })} /></label>)}
      </div>
      {origens.length > 0 && <div className="tabela" style={{ maxHeight: 220, overflow: 'auto' }}><table><tbody>{origens.map(o => <tr key={o.id}><td><label className="check"><input type="checkbox" checked={escolhidos.includes(o.id)}
        onChange={e => setEscolhidos(e.target.checked ? [...escolhidos, o.id] : escolhidos.filter(x => x !== o.id))} /> {o.rotulo}</label></td></tr>)}</tbody></table></div>}
      {modelo && <div className="botoes">
        <button disabled={ocupado || (modelo.entidade_origem !== 'LIVRE' && escolhidos.length !== 1)} onClick={() => executar(async () => setPrevia(await api('/documentos/geracoes/previa', { body: corpo(escolhidos[0]) })))}>Prévia</button>
        <button className="primario" disabled={ocupado || (modelo.entidade_origem !== 'LIVRE' && !escolhidos.length)} onClick={() => executar(async () => {
          if (modelo.entidade_origem === 'LIVRE' || escolhidos.length === 1) setDetalhe(await api('/documentos/geracoes', { body: corpo(escolhidos[0]) }))
          else await api('/documentos/geracoes/lote', { body: { modelo_id: Number(modeloId), origem_ids: escolhidos, valores } })
          await carregar()
        })}>{escolhidos.length > 1 ? `Gerar ${escolhidos.length} documentos` : 'Gerar documento'}</button></div>}
      {previa && <pre style={{ whiteSpace: 'pre-wrap' }}>{previa.texto}</pre>}
    </div>}
    <h2>Execuções</h2>
    <div className="tabela"><table><thead><tr><th>ID</th><th>Data</th><th>Modelo / revisão</th><th>Origem</th><th>Arquivo</th><th>Hash</th><th>Resultado</th><th></th></tr></thead>
      <tbody>{execucoes.map(g => <tr key={g.id}><td>{g.id}</td><td>{quando(g.data)}</td><td>{g.modelo} · rev. {g.revisao ?? '—'}</td><td>{g.entidade_origem} {g.origem_id ?? ''}</td><td>{g.arquivo_nome ?? '—'}</td><td><Hash h={g.sha256} /></td>
        <td><Situacao s={g.resultado} /><br /><small>{g.mensagem}</small></td>
        <td>{g.documento_id && pode('DOC_DOCUMENTOS', 'baixar') && <button className="pequeno" onClick={() => executar(() => baixar(`/documentos/${g.documento_id}/versoes/1/arquivo`, { nome: g.arquivo_nome }))}>Baixar</button>}</td></tr>)}</tbody></table>
      {!execucoes.length && <p className="vazio">Nenhuma geração registrada.</p>}</div>
    {detalhe && <Modal titulo="Documento gerado" onFechar={() => setDetalhe(null)} estreito>
      <p>Documento #{detalhe.documento_id} criado na biblioteca em rascunho.</p><p>Arquivo {detalhe.arquivo_nome}</p><p>SHA-256 <Hash h={detalhe.sha256} /></p>
      <p className="muted">Na biblioteca ele segue para revisão, publicação ou assinatura.</p></Modal>}
  </>
}

// ---- Assinaturas eletrônicas (ERP-0401) -------------------------------------------------------------

const novoEnvelope = () => ({ documento_id: '', versao: '', titulo: '', mensagem: '', fluxo: 'SEQUENCIAL', metodo_verificacao: 'LOGIN', prazo: hoje(7), signatarios: [] as any[] })

export function Assinaturas() {
  const { pode, me } = useAuth()
  const { erro, setErro, ocupado, executar } = useErro()
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const [minhas, setMinhas] = useState(false)
  const [docs, setDocs] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [links, setLinks] = useState<any[]>([])
  const [motivo, setMotivo] = useState('')
  const carregar = useCallback(() => api<any[]>(`/documentos/assinaturas?minhas=${minhas}${estado ? `&estado=${estado}` : ''}`).then(setLista).catch(e => setErro(e.message)), [estado, minhas])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => {
    if (pode('DOC_ASSINATURAS', 'incluir')) {
      api<any[]>('/documentos/assinaturas/usuarios').then(setUsuarios).catch(() => undefined)
      api<any[]>('/documentos?limit=500').then(d => setDocs(d.filter(x => x.versao_atual > 0 && x.estado !== 'DESCARTADO'))).catch(() => undefined)
    }
  }, [])
  const abrir = (id: number) => executar(async () => { setSel(await api(`/documentos/assinaturas/${id}`)); setForm(null); setLinks([]); setMotivo('') })
  const editar = () => setForm({ ...sel, versao: sel.versao, signatarios: sel.signatarios.map((s: any) => ({ ordem: s.ordem, nome: s.nome, email: s.email, cpf: s.cpf ?? '', papel: s.papel, canal: s.canal, usuario_id: s.usuario_id })) })
  const salvar = (e: React.FormEvent) => {
    e.preventDefault()
    executar(async () => {
      const corpo = { documento_id: Number(form.documento_id), versao: form.versao ? Number(form.versao) : null, titulo: form.titulo, mensagem: form.mensagem, fluxo: form.fluxo,
        metodo_verificacao: form.metodo_verificacao, prazo: form.prazo, signatarios: form.signatarios.map((s: any) => ({ ...s, ordem: s.ordem ? Number(s.ordem) : null, cpf: s.cpf || null, usuario_id: s.canal === 'INTERNO' ? Number(s.usuario_id) || null : null })) }
      setSel(await api(`/documentos/assinaturas${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body: corpo })); setForm(null); carregar()
    })
  }
  const setSig = (i: number, k: string, v: any) => setForm({ ...form, signatarios: form.signatarios.map((s: any, j: number) => j === i ? { ...s, [k]: v } : s) })
  const meu = sel?.signatarios?.find((s: any) => s.usuario_id === me.usuario.id && s.estado === 'PENDENTE')
  const linkDe = (t: string) => `${window.location.origin}/assinar/${t}`
  return <>
    <div className="topo"><h1>Assinaturas eletrônicas</h1>{pode('DOC_ASSINATURAS', 'incluir') && <button className="primario" onClick={() => { setSel(null); setForm(novoEnvelope()) }}>Novo envelope</button>}</div>
    {erro && !sel && !form && <div className="erro">{erro}</div>}
    <div className="filtros"><label>Estado<select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todos</option>{['RASCUNHO', 'EM_ASSINATURA', 'CONCLUIDO', 'RECUSADO', 'CANCELADO'].map(s => <option key={s}>{s}</option>)}</select></label>
      <label className="check"><input type="checkbox" checked={minhas} onChange={e => setMinhas(e.target.checked)} /> Aguardando minha assinatura</label></div>
    <div className="tabela"><table><thead><tr><th>Envelope</th><th>Documento</th><th>Fluxo / método</th><th>Prazo</th><th>Assinaturas</th><th>Estado</th><th></th></tr></thead>
      <tbody>{lista.map(e => <tr key={e.id}><td>{e.titulo}</td><td>{e.nome_arquivo} (v{e.versao})</td><td>{e.fluxo} / {e.metodo_verificacao}</td><td>{dataBR(e.prazo)}</td><td>{e.assinados}/{e.total_signatarios}</td><td><Situacao s={e.estado} /></td>
        <td><button className="pequeno" onClick={() => abrir(e.id)}>Abrir</button></td></tr>)}</tbody></table>
      {!lista.length && <p className="vazio">Nenhum envelope.</p>}</div>
    {form && <Modal titulo={form.id ? 'Editar envelope' : 'Novo envelope'} onFechar={() => setForm(null)} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <form onSubmit={salvar}><div className="form">
        <label className="span2">Documento<select required value={form.documento_id} onChange={e => setForm({ ...form, documento_id: e.target.value })}><option value="">Selecione</option>{docs.map(d => <option key={d.id} value={d.id}>{d.titulo} (v{d.versao_publicada ?? d.versao_atual})</option>)}</select></label>
        <label>Versão (vazio = publicada)<input type="number" min={1} value={form.versao ?? ''} onChange={e => setForm({ ...form, versao: e.target.value })} /></label>
        <label>Prazo de assinatura<input type="date" required min={hoje()} value={form.prazo} onChange={e => setForm({ ...form, prazo: e.target.value })} /></label>
        <label className="span2">Título<input required minLength={3} value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
        <label>Fluxo<select value={form.fluxo} onChange={e => setForm({ ...form, fluxo: e.target.value })}><option value="SEQUENCIAL">Sequencial (ordem)</option><option value="PARALELO">Paralelo</option></select></label>
        <label>Método de verificação<select value={form.metodo_verificacao} onChange={e => setForm({ ...form, metodo_verificacao: e.target.value })}><option value="LOGIN">Login / link</option><option value="LINK_CPF">Link com CPF</option><option value="CERTIFICADO_ICP">Certificado ICP-Brasil (A1 da filial)</option></select></label>
        <label className="span4">Mensagem aos signatários<textarea rows={2} value={form.mensagem} onChange={e => setForm({ ...form, mensagem: e.target.value })} /></label>
      </div>
        <h3>Signatários</h3>
        <div className="tabela"><table><thead><tr><th>Ordem</th><th>Nome</th><th>E-mail</th><th>CPF</th><th>Papel</th><th>Canal</th><th>Usuário</th><th></th></tr></thead>
          <tbody>{form.signatarios.map((s: any, i: number) => <tr key={i}>
            <td><input type="number" min={1} style={{ width: 60 }} value={s.ordem ?? ''} onChange={e => setSig(i, 'ordem', e.target.value)} /></td>
            <td><input required value={s.nome} onChange={e => setSig(i, 'nome', e.target.value)} /></td>
            <td><input required type="email" value={s.email} onChange={e => setSig(i, 'email', e.target.value)} /></td>
            <td><input value={s.cpf} onChange={e => setSig(i, 'cpf', e.target.value)} /></td>
            <td><select value={s.papel} onChange={e => setSig(i, 'papel', e.target.value)}>{['PARTE', 'CONTRATANTE', 'CONTRATADO', 'TESTEMUNHA', 'APROVADOR', 'INTERVENIENTE', 'RESPONSAVEL_LEGAL'].map(p => <option key={p}>{p}</option>)}</select></td>
            <td><select value={s.canal} onChange={e => setSig(i, 'canal', e.target.value)}><option value="INTERNO">Interno</option><option value="LINK">Link externo</option></select></td>
            <td>{s.canal === 'INTERNO' && <select required value={s.usuario_id ?? ''} onChange={e => { const u = usuarios.find(x => String(x.id) === e.target.value); setForm({ ...form, signatarios: form.signatarios.map((x: any, j: number) => j === i ? { ...x, usuario_id: e.target.value, nome: x.nome || u?.nome || '', email: x.email || u?.email || '' } : x) }) }}>
              <option value="">Selecione</option>{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select>}</td>
            <td><button type="button" className="pequeno" onClick={() => setForm({ ...form, signatarios: form.signatarios.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>)}</tbody></table></div>
        <div className="botoes"><button type="button" onClick={() => setForm({ ...form, signatarios: [...form.signatarios, { ordem: form.signatarios.length + 1, nome: '', email: '', cpf: '', papel: 'PARTE', canal: 'INTERNO', usuario_id: '' }] })}>Adicionar signatário</button>
          <button className="primario" disabled={ocupado}>Salvar envelope</button></div>
      </form></Modal>}
    {sel && !form && <Modal titulo={sel.titulo} onFechar={() => setSel(null)} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <p><Situacao s={sel.estado} /> · {sel.nome_arquivo} v{sel.versao} · prazo {dataBR(sel.prazo)} · {sel.fluxo} · {sel.metodo_verificacao}</p>
      <p>SHA-256 do documento: <Hash h={sel.sha256} /></p>
      {sel.codigo_verificacao && <p>Código de verificação pública: <strong>{sel.codigo_verificacao}</strong> · <a href={`/verificar-assinatura/${sel.codigo_verificacao}`} target="_blank" rel="noreferrer">abrir verificação</a></p>}
      {sel.motivo_encerramento && <p className="aviso">{sel.motivo_encerramento}</p>}
      <label>Justificativa (recusa ou cancelamento)<input value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        {sel.estado === 'RASCUNHO' && pode('DOC_ASSINATURAS', 'alterar') && <button onClick={editar}>Editar</button>}
        {sel.estado === 'RASCUNHO' && pode('DOC_ASSINATURAS', 'enviar') && <button className="primario" disabled={ocupado} onClick={() => executar(async () => { const r = await api(`/documentos/assinaturas/${sel.id}/enviar`, { body: {} }); setSel(r.envelope); setLinks(r.links); carregar() })}>Enviar para assinatura</button>}
        {meu && pode('DOC_ASSINATURAS', 'assinar') && <><button className="primario" disabled={ocupado || !meu.liberado} onClick={() => executar(async () => { if (!(await confirmar(`Assinar eletronicamente ${sel.nome_arquivo}?`))) return; setSel(await api(`/documentos/assinaturas/${sel.id}/assinar`, { body: {} })); carregar() })}>{sel.metodo_verificacao === 'CERTIFICADO_ICP' ? 'Assinar com certificado ICP-Brasil' : 'Assinar'}</button>
          <button disabled={ocupado} onClick={() => executar(async () => { setSel(await api(`/documentos/assinaturas/${sel.id}/recusar`, { body: { motivo } })); carregar() })}>Recusar</button></>}
        {['RASCUNHO', 'EM_ASSINATURA'].includes(sel.estado) && pode('DOC_ASSINATURAS', 'cancelar') && <button className="perigo" disabled={ocupado} onClick={() => executar(async () => { if (!(await confirmar('Cancelar o envelope? Os links deixam de funcionar.'))) return; setSel(await api(`/documentos/assinaturas/${sel.id}/cancelar`, { body: { motivo } })); carregar() })}>Cancelar envelope</button>}
        {sel.manifesto_sha256 && <button onClick={() => executar(() => baixar(`/documentos/assinaturas/${sel.id}/manifesto`))}>Manifesto de evidências (PDF)</button>}
      </div>
      {links.length > 0 && <div className="aviso"><p>Links secretos dos signatários externos — copie agora, eles não serão exibidos de novo:</p>
        {links.map(l => <p key={l.signatario_id}>{l.nome} ({l.email}): <code style={{ overflowWrap: 'anywhere' }}>{linkDe(l.token)}</code></p>)}</div>}
      <div className="tabela"><table><thead><tr><th>Ordem</th><th>Signatário</th><th>Papel / canal</th><th>Situação</th><th>Data</th><th>Evidências</th></tr></thead>
        <tbody>{sel.signatarios.map((s: any) => <tr key={s.id}><td>{s.ordem}</td><td>{s.nome}<br /><small>{s.email}</small></td><td>{s.papel} / {s.canal}</td>
          <td><Situacao s={s.estado} />{s.liberado && <small> · sua vez</small>}</td><td>{quando(s.data)}</td>
          <td><small>{s.metodo ?? '—'} · IP {s.ip ?? '—'}{s.certificado && <> · {s.certificado.titular} (série {s.certificado.numero_serie})</>}{s.motivo_recusa && <> · Recusa: {s.motivo_recusa}</>}</small>
            {s.assinatura_cms && <button className="pequeno" onClick={() => executar(() => baixar(`/documentos/assinaturas/${sel.id}/signatarios/${s.id}/p7s`))}>.p7s</button>}</td></tr>)}</tbody></table></div>
    </Modal>}
  </>
}

// páginas públicas (sem login): signatário externo e verificação
export function AssinaturaPublica() {
  const { token = '' } = useParams()
  const [info, setInfo] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [nome, setNome] = useState('')
  const [cpf, setCpf] = useState('')
  const [aceite, setAceite] = useState(false)
  const [motivo, setMotivo] = useState('')
  useEffect(() => { api(`/publico/assinaturas/${token}`).then(setInfo).catch(e => setErro(e.message)) }, [token])
  const enviar = async (caminho: string, body: any) => { setErro(''); try { setInfo(await api(`/publico/assinaturas/${token}/${caminho}`, { body })) } catch (e: any) { setErro(e.message) } }
  return <div className="card" style={{ maxWidth: 720, margin: '32px auto' }}>
    <h1>Assinatura eletrônica</h1>
    {erro && <div className="erro" role="alert">{erro}</div>}
    {info && <>
      <p><strong>{info.envelope}</strong> · {info.documento}</p>
      {info.mensagem && <p>{info.mensagem}</p>}
      <p>Signatário: {info.signatario} ({info.papel}) · prazo {dataBR(info.prazo)} · situação <Situacao s={info.situacao} /></p>
      <p>SHA-256 do documento: <Hash h={info.sha256} /></p>
      <button onClick={() => baixar(`/publico/assinaturas/${token}/documento`).catch(e => setErro(e.message))}>Baixar documento para leitura</button>
      {info.situacao === 'PENDENTE' && (info.sua_vez ? <form className="form" onSubmit={e => { e.preventDefault(); enviar('assinar', { nome, cpf: cpf || null, aceite }) }}>
        <label className="span2">Confirme seu nome completo<input required value={nome} onChange={e => setNome(e.target.value)} /></label>
        {info.exige_cpf && <label className="span2">CPF<input required value={cpf} onChange={e => setCpf(e.target.value)} /></label>}
        <label className="span4 check"><input type="checkbox" checked={aceite} onChange={e => setAceite(e.target.checked)} /> Li o documento e concordo em assiná-lo eletronicamente. Data, hora, IP e o hash do arquivo serão registrados.</label>
        <div className="span4 botoes"><button className="primario">Assinar</button></div>
        <label className="span3">Motivo da recusa<input value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
        <div className="botoes"><button type="button" className="perigo" onClick={() => enviar('recusar', { motivo })}>Recusar</button></div>
      </form> : <p className="aviso">Aguardando os signatários anteriores ou envelope encerrado.</p>)}
      {info.situacao === 'ASSINADO' && <p>Assinado em {quando(info.assinado_em)}. Código de verificação: <strong>{info.codigo_verificacao}</strong></p>}
    </>}
  </div>
}

export function VerificacaoAssinatura() {
  const { codigo = '' } = useParams()
  const [info, setInfo] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [hash, setHash] = useState('')
  const verificar = (sha?: string) => api(`/publico/verificacao/${encodeURIComponent(codigo)}${sha ? `?sha256=${sha}` : ''}`).then(setInfo).catch(e => setErro(e.message))
  useEffect(() => { verificar() }, [codigo])
  const conferirArquivo = async (f?: File | null) => {
    if (!f) return
    const digest = await crypto.subtle.digest('SHA-256', await f.arrayBuffer())
    const h = [...new Uint8Array(digest)].map(b => b.toString(16).padStart(2, '0')).join('')
    setHash(h); verificar(h)
  }
  return <div className="card" style={{ maxWidth: 760, margin: '32px auto' }}>
    <h1>Verificação de assinatura</h1>
    {erro && <div className="erro" role="alert">{erro}</div>}
    {info && <>
      <p><strong>{info.titulo}</strong> · {info.documento} · <Situacao s={info.estado} /></p>
      <p>SHA-256 registrado: <Hash h={info.sha256} /></p>
      <label>Conferir um arquivo (o hash é calculado no seu navegador)<input type="file" onChange={e => conferirArquivo(e.target.files?.[0])} /></label>
      {info.confere != null && <p className={info.confere ? 'aviso' : 'erro'}>{info.confere ? 'O arquivo confere com o documento assinado.' : `O arquivo NÃO confere (hash ${hash}).`}</p>}
      <div className="tabela"><table><thead><tr><th>Ordem</th><th>Signatário</th><th>Papel</th><th>Situação</th><th>Data</th><th>Método</th></tr></thead>
        <tbody>{info.signatarios.map((s: any) => <tr key={s.ordem + s.email}><td>{s.ordem}</td><td>{s.nome}<br /><small>{s.email}</small></td><td>{s.papel}</td><td><Situacao s={s.estado} /></td><td>{quando(s.data)}</td><td>{s.metodo ?? '—'}{s.certificado ? ` · ${s.certificado}` : ''}</td></tr>)}</tbody></table></div>
    </>}
  </div>
}

// ---- Gestão de versões (ERP-0402) -------------------------------------------------------------------

export function VersoesDocumentos() {
  const { pode } = useAuth()
  const { erro, ocupado, executar } = useErro()
  const [lista, setLista] = useState<any[]>([])
  const [filtro, setFiltro] = useState({ documento_id: '', categoria: '', pendentes: false })
  const [comparacao, setComparacao] = useState<any>(null)
  const [restaurar, setRestaurar] = useState<any>(null)
  const carregar = () => executar(async () => setLista(await api(`/documentos/versoes?pendentes=${filtro.pendentes}${filtro.documento_id ? `&documento_id=${filtro.documento_id}` : ''}${filtro.categoria ? `&categoria=${filtro.categoria}` : ''}`)))
  useEffect(() => { carregar() }, [])
  return <>
    <div className="topo"><h1>Gestão de versões</h1></div>
    {erro && <div className="erro" role="alert">{erro}</div>}
    <form className="filtros" onSubmit={e => { e.preventDefault(); carregar() }}>
      <label>Documento (id)<input type="number" value={filtro.documento_id} onChange={e => setFiltro({ ...filtro, documento_id: e.target.value })} /></label>
      <label>Motivo<select value={filtro.categoria} onChange={e => setFiltro({ ...filtro, categoria: e.target.value })}><option value="">Todos</option>{['CORRECAO', 'ATUALIZACAO_LEGAL', 'REVISAO_PERIODICA', 'MELHORIA', 'RESTAURACAO', 'OUTRO'].map(c => <option key={c}>{c}</option>)}</select></label>
      <label className="check"><input type="checkbox" checked={filtro.pendentes} onChange={e => setFiltro({ ...filtro, pendentes: e.target.checked })} /> Sem aprovação</label>
      <button disabled={ocupado}>Pesquisar</button></form>
    <div className="tabela"><table><thead><tr><th>Documento</th><th>Versão anterior → nova</th><th>Hash antes</th><th>Hash depois</th><th>Editor</th><th>Motivo</th><th>Aprovador</th><th></th></tr></thead>
      <tbody>{lista.map(v => <tr key={v.id}><td>#{v.documento_id} {v.documento}<br /><small>{v.nome}</small></td><td>{v.versao_anterior ?? '—'} → {v.numero}</td><td><Hash h={v.hash_antes} /></td><td><Hash h={v.hash_depois} /></td>
        <td>#{v.editor_id}<br /><small>{quando(v.criado_em)}</small></td><td>{v.categoria_motivo}<br /><small>{v.motivo}</small></td><td>{v.aprovado_por ? `#${v.aprovado_por}` : 'Pendente'}</td>
        <td>{v.versao_anterior && <button className="pequeno" onClick={() => executar(async () => setComparacao(await api(`/documentos/${v.documento_id}/versoes/comparar?de=${v.versao_anterior}&para=${v.numero}`)))}>Diferenças</button>}
          {pode('DOC_DOCUMENTOS', 'alterar') && <button className="pequeno" onClick={() => setRestaurar({ ...v, motivo: '', categoria: 'RESTAURACAO' })}>Restaurar</button>}</td></tr>)}</tbody></table>
      {!lista.length && <p className="vazio">Nenhuma versão no filtro.</p>}</div>
    {comparacao && <Modal titulo={`Versão ${comparacao.versao_anterior} → ${comparacao.nova_versao}`} onFechar={() => setComparacao(null)} largo>
      <p>Editor #{comparacao.editor} · aprovador {comparacao.aprovador ? `#${comparacao.aprovador}` : 'pendente'} · motivo {comparacao.categoria_motivo}: {comparacao.motivo}</p>
      <p>Hash antes <Hash h={comparacao.hash_antes} /><br />Hash depois <Hash h={comparacao.hash_depois} /></p>
      {!comparacao.comparavel && <p className="aviso">{comparacao.observacao}</p>}
      <div className="tabela"><table><thead><tr><th>Seção</th><th>Anterior</th><th>Novo</th></tr></thead>
        <tbody>{comparacao.diferencas.map((d: any, i: number) => <tr key={i}><td>{d.secao}</td><td style={{ whiteSpace: 'pre-wrap', background: '#fdecea' }}>{d.anterior}</td><td style={{ whiteSpace: 'pre-wrap', background: '#e8f5e9' }}>{d.novo}</td></tr>)}</tbody></table>
        {comparacao.comparavel && !comparacao.diferencas.length && <p className="vazio">Sem diferença de texto (mudou só o arquivo).</p>}</div></Modal>}
    {restaurar && <Modal titulo={`Restaurar v${restaurar.numero} de ${restaurar.documento}`} onFechar={() => setRestaurar(null)} estreito>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <p className="muted">Cria uma nova versão com o conteúdo da v{restaurar.numero}; o histórico é preservado e o documento volta a rascunho.</p>
      <label>Motivo<input value={restaurar.motivo} onChange={e => setRestaurar({ ...restaurar, motivo: e.target.value })} /></label>
      <div className="botoes"><button className="primario" disabled={ocupado} onClick={() => executar(async () => { await api(`/documentos/${restaurar.documento_id}/versoes/${restaurar.numero}/restaurar`, { body: { motivo: restaurar.motivo, categoria: restaurar.categoria } }); setRestaurar(null); carregar() })}>Restaurar</button></div>
    </Modal>}
  </>
}

// ---- Prazo de guarda e descarte (ERP-0403) ----------------------------------------------------------

const novaClasse = () => ({ codigo: '', nome: '', descricao: '', prazo_anos: 5, evento_inicial: 'CRIACAO', destinacao: 'ELIMINAR', base_legal: '', fiscal: false, ativo: true })

export function Temporalidade() {
  const { pode, me } = useAuth()
  const { erro, setErro, ocupado, executar } = useErro()
  const [aba, setAba] = useState<'painel' | 'classes' | 'descartes'>('painel')
  const [classes, setClasses] = useState<any[]>([])
  const [painel, setPainel] = useState<any[]>([])
  const [situacao, setSituacao] = useState('')
  const [lotes, setLotes] = useState<any[]>([])
  const [classe, setClasse] = useState<any>(null)
  const [selecao, setSelecao] = useState<number[]>([])
  const [justificativa, setJustificativa] = useState('')
  const [lote, setLote] = useState<any>(null)
  const [parecer, setParecer] = useState('')
  const [vinculo, setVinculo] = useState<any>(null)
  const carregar = () => {
    api<any[]>('/documentos/temporalidade/classes').then(setClasses).catch(e => setErro(e.message))
    api<any[]>(`/documentos/temporalidade/painel${situacao ? `?situacao=${situacao}` : ''}`).then(setPainel).catch(e => setErro(e.message))
    api<any[]>('/documentos/temporalidade/descartes').then(setLotes).catch(e => setErro(e.message))
  }
  useEffect(carregar, [situacao])
  const decidir = (caminho: string) => executar(async () => { setLote(await api(`/documentos/temporalidade/descartes/${lote.id}/${caminho}`, { body: { parecer } })); setParecer(''); carregar() })
  return <>
    <div className="topo"><h1>Prazo de guarda e descarte</h1></div>
    {erro && <div className="erro" role="alert">{erro}</div>}
    <div className="abas">{([['painel', 'Documentos e retenção'], ['classes', 'Tabela de temporalidade'], ['descartes', 'Descartes']] as const).map(([k, n]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{n}</button>)}</div>
    {aba === 'painel' && <>
      <div className="filtros"><label>Estado da retenção<select value={situacao} onChange={e => setSituacao(e.target.value)}><option value="">Todos</option>{['EM_GUARDA', 'ELEGIVEL', 'VENCIDO', 'LEGAL_HOLD', 'PERMANENTE', 'DESCARTADO'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      {pode('DOC_TEMPORALIDADE', 'incluir') && selecao.length > 0 && <div className="card"><label>Justificativa do descarte de {selecao.length} documento(s)<input value={justificativa} onChange={e => setJustificativa(e.target.value)} /></label>
        <button className="primario" disabled={ocupado} onClick={() => executar(async () => { const l = await api('/documentos/temporalidade/descartes', { body: { documentos: selecao, justificativa } }); setSelecao([]); setJustificativa(''); setLote(l); setAba('descartes'); carregar() })}>Criar lote de descarte</button></div>}
      <div className="tabela"><table><thead><tr><th></th><th>Documento</th><th>Classe</th><th>Vencimento</th><th>Hash atual</th><th>Estado retenção</th><th></th></tr></thead>
        <tbody>{painel.map(d => <tr key={d.id}><td>{d.estado_retencao === 'ELEGIVEL' && <input type="checkbox" checked={selecao.includes(d.id)} onChange={e => setSelecao(e.target.checked ? [...selecao, d.id] : selecao.filter(x => x !== d.id))} />}</td>
          <td>#{d.id} {d.titulo}<br /><small>{d.tipo} · {d.estado}</small></td><td>{d.classe ?? '—'}<br /><small>{d.base_retencao}</small></td><td>{d.reter_ate === '9999-12-31' ? 'Permanente' : dataBR(d.reter_ate)}</td><td><Hash h={d.hash} /></td><td><Situacao s={d.estado_retencao} /></td>
          <td>{pode('DOC_TEMPORALIDADE', 'alterar') && d.estado !== 'DESCARTADO' && <button className="pequeno" onClick={() => setVinculo({ id: d.id, titulo: d.titulo, classe_id: d.classe_id ?? '', motivo: '' })}>Classe</button>}</td></tr>)}</tbody></table>
        {!painel.length && <p className="vazio">Nenhum documento neste filtro.</p>}</div></>}
    {aba === 'classes' && <>
      {pode('DOC_TEMPORALIDADE', 'incluir') && <button className="primario" onClick={() => setClasse(novaClasse())}>Nova classe</button>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Classe documental</th><th>Prazo</th><th>Contagem</th><th>Destinação</th><th>Base legal</th><th>Situação</th><th></th></tr></thead>
        <tbody>{classes.map(c => <tr key={c.id}><td>{c.codigo}</td><td>{c.nome}{c.fiscal && <small> · fiscal</small>}</td><td>{c.destinacao === 'GUARDA_PERMANENTE' ? 'Permanente' : `${c.prazo_anos} anos`}</td><td>{c.evento_inicial}</td><td>{c.destinacao}</td><td>{c.base_legal}</td><td>{c.ativo ? 'Ativa' : 'Inativa'}</td>
          <td>{pode('DOC_TEMPORALIDADE', 'alterar') && <button className="pequeno" onClick={() => setClasse({ ...c })}>Editar</button>}</td></tr>)}</tbody></table></div></>}
    {aba === 'descartes' && <div className="tabela"><table><thead><tr><th>Número</th><th>Documentos</th><th>Justificativa</th><th>Solicitante</th><th>Aprovador</th><th>Estado</th><th></th></tr></thead>
      <tbody>{lotes.map(l => <tr key={l.id}><td>{l.numero}</td><td>{l.itens.length}</td><td>{l.justificativa}</td><td>#{l.solicitante_id}</td><td>{l.aprovador_id ? `#${l.aprovador_id}` : '—'}</td><td><Situacao s={l.estado} /></td>
        <td><button className="pequeno" onClick={() => setLote(l)}>Abrir</button></td></tr>)}</tbody></table>
      {!lotes.length && <p className="vazio">Nenhum lote. Selecione documentos elegíveis na primeira aba.</p>}</div>}
    {classe && <Modal titulo={classe.id ? `Classe ${classe.codigo}` : 'Nova classe documental'} onFechar={() => setClasse(null)}>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <form className="form" onSubmit={e => { e.preventDefault(); executar(async () => { const corpo = Object.fromEntries(Object.keys(novaClasse()).map(k => [k, classe[k]])); await api(`/documentos/temporalidade/classes${classe.id ? `/${classe.id}` : ''}`, { method: classe.id ? 'PUT' : 'POST', body: { ...corpo, prazo_anos: Number(classe.prazo_anos) } }); setClasse(null); carregar() }) }}>
        <label>Código<input required value={classe.codigo} onChange={e => setClasse({ ...classe, codigo: e.target.value })} /></label>
        <label className="span3">Classe documental<input required minLength={3} value={classe.nome} onChange={e => setClasse({ ...classe, nome: e.target.value })} /></label>
        <label>Prazo de guarda (anos)<input type="number" min={0} max={100} value={classe.prazo_anos} onChange={e => setClasse({ ...classe, prazo_anos: e.target.value })} /></label>
        <label>Contar a partir de<select value={classe.evento_inicial} onChange={e => setClasse({ ...classe, evento_inicial: e.target.value })}><option value="CRIACAO">Criação</option><option value="VALIDADE">Validade</option></select></label>
        <label>Destinação final<select value={classe.destinacao} onChange={e => setClasse({ ...classe, destinacao: e.target.value })}><option value="ELIMINAR">Eliminar</option><option value="GUARDA_PERMANENTE">Guarda permanente</option></select></label>
        <label className="check"><input type="checkbox" checked={classe.fiscal} onChange={e => setClasse({ ...classe, fiscal: e.target.checked })} /> Documento fiscal</label>
        <label className="span4">Base legal da retenção<input required minLength={5} value={classe.base_legal} onChange={e => setClasse({ ...classe, base_legal: e.target.value })} /></label>
        <label className="span4">Descrição<textarea rows={2} value={classe.descricao} onChange={e => setClasse({ ...classe, descricao: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={classe.ativo} onChange={e => setClasse({ ...classe, ativo: e.target.checked })} /> Ativa</label>
        <div className="span4 botoes"><button className="primario" disabled={ocupado}>Salvar</button></div></form></Modal>}
    {vinculo && <Modal titulo={`Classe de ${vinculo.titulo}`} onFechar={() => setVinculo(null)} estreito>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <label>Classe<select value={vinculo.classe_id} onChange={e => setVinculo({ ...vinculo, classe_id: e.target.value })}><option value="">Selecione</option>{classes.filter(c => c.ativo).map(c => <option key={c.id} value={c.id}>{c.codigo} — {c.nome}</option>)}</select></label>
      <label>Motivo<input value={vinculo.motivo} onChange={e => setVinculo({ ...vinculo, motivo: e.target.value })} /></label>
      <p className="muted">O prazo de guarda é recalculado e nunca diminui.</p>
      <div className="botoes"><button className="primario" disabled={ocupado} onClick={() => executar(async () => { await api(`/documentos/${vinculo.id}/classe`, { method: 'PUT', body: { classe_id: Number(vinculo.classe_id), motivo: vinculo.motivo } }); setVinculo(null); carregar() })}>Vincular</button></div></Modal>}
    {lote && <Modal titulo={`Descarte ${lote.numero}`} onFechar={() => setLote(null)} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <p><Situacao s={lote.estado} /> · solicitado por #{lote.solicitante_id} · {lote.justificativa}</p>
      {lote.parecer && <p>Parecer: {lote.parecer} {lote.decidido_em && `(${quando(lote.decidido_em)})`}</p>}
      <div className="tabela"><table><thead><tr><th>Documento</th><th>Classe / base</th><th>Guardar até</th><th>Versões e hashes</th></tr></thead>
        <tbody>{lote.itens.map((i: any) => <tr key={i.documento_id}><td>#{i.documento_id} {i.titulo}</td><td>{i.classe ?? '—'} / {i.base_retencao}</td><td>{dataBR(i.reter_ate)}</td><td>{i.versoes.map((v: any) => <div key={v.numero}><small>v{v.numero} <Hash h={v.sha256} /></small></div>)}</td></tr>)}</tbody></table></div>
      {['RASCUNHO', 'EM_APROVACAO'].includes(lote.estado) && <><label>Parecer / justificativa<input value={parecer} onChange={e => setParecer(e.target.value)} /></label>
        <div className="botoes" style={{ justifyContent: 'flex-start' }}>
          {lote.estado === 'RASCUNHO' && pode('DOC_TEMPORALIDADE', 'alterar') && <button disabled={ocupado} onClick={() => decidir('enviar')}>Enviar para aprovação</button>}
          {lote.estado === 'EM_APROVACAO' && pode('DOC_TEMPORALIDADE', 'aprovar') && <><button className="perigo" disabled={ocupado || lote.solicitante_id === me.usuario.id} onClick={async () => (await confirmar('Eliminar definitivamente os arquivos? Hashes e eventos ficam preservados.')) && decidir('decisao/aprovar')}>Aprovar e eliminar</button>
            <button disabled={ocupado || lote.solicitante_id === me.usuario.id} onClick={() => decidir('decisao/reprovar')}>Reprovar</button></>}
          {pode('DOC_TEMPORALIDADE', 'alterar') && <button disabled={ocupado} onClick={() => decidir('cancelar')}>Cancelar pedido</button>}
        </div><p className="muted">A aprovação exige outra pessoa e revalida legal hold e prazo de cada documento.</p></>}
      {lote.termo_sha256 && <p><button onClick={() => executar(() => baixar(`/documentos/temporalidade/descartes/${lote.id}/termo`))}>Termo de eliminação (PDF)</button> SHA-256 <Hash h={lote.termo_sha256} /></p>}
    </Modal>}
  </>
}

// ---- Pesquisa e auditoria documental (ERP-0404) -----------------------------------------------------

export function PesquisaDocumental() {
  const { pode } = useAuth()
  const { erro, ocupado, executar } = useErro()
  const [aba, setAba] = useState<'pesquisa' | 'trilha'>('pesquisa')
  const [f, setF] = useState<any>({ q: '', texto: '', tipo: '', classificacao: '', estado: '', de: '', ate: '' })
  const [resultado, setResultado] = useState<any[] | null>(null)
  const [t, setT] = useState<any>({ documento_id: '', usuario_id: '', operacao: '', resultado: '', recurso: '', inicio: '', fim: '' })
  const [trilha, setTrilha] = useState<any[]>([])
  const qs = (o: any) => Object.entries(o).filter(([, v]) => v !== '' && v != null).map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&')
  const buscarTrilha = () => executar(async () => setTrilha(await api(`/documentos/auditoria/trilha?${qs(t)}`)))
  useEffect(() => { if (aba === 'trilha') buscarTrilha() }, [aba])
  return <>
    <div className="topo"><h1>Pesquisa e auditoria documental</h1></div>
    {erro && <div className="erro" role="alert">{erro}</div>}
    <div className="abas"><button className={aba === 'pesquisa' ? 'ativa' : ''} onClick={() => setAba('pesquisa')}>Pesquisa</button><button className={aba === 'trilha' ? 'ativa' : ''} onClick={() => setAba('trilha')}>Trilha de acesso</button></div>
    {aba === 'pesquisa' && <>
      <form className="filtros" onSubmit={e => { e.preventDefault(); executar(async () => setResultado(await api(`/documentos/pesquisa?${qs(f)}`))) }}>
        <label>Título, tag ou área<input value={f.q} onChange={e => setF({ ...f, q: e.target.value })} /></label>
        <label>Conteúdo (texto dos arquivos)<input value={f.texto} onChange={e => setF({ ...f, texto: e.target.value })} /></label>
        <label>Tipo<input value={f.tipo} onChange={e => setF({ ...f, tipo: e.target.value })} /></label>
        <label>Sigilo<select value={f.classificacao} onChange={e => setF({ ...f, classificacao: e.target.value })}><option value="">Todos</option><option>INTERNO</option><option>RESTRITO</option></select></label>
        <label>Estado<select value={f.estado} onChange={e => setF({ ...f, estado: e.target.value })}><option value="">Todos</option>{['RASCUNHO', 'EM_REVISAO', 'PUBLICADO', 'ARQUIVADO', 'EM_DESCARTE', 'DESCARTADO'].map(s => <option key={s}>{s}</option>)}</select></label>
        <label>Criado de<input type="date" value={f.de} onChange={e => setF({ ...f, de: e.target.value })} /></label>
        <label>até<input type="date" value={f.ate} onChange={e => setF({ ...f, ate: e.target.value })} /></label>
        <button className="primario" disabled={ocupado}>Pesquisar</button></form>
      <p className="muted">Só aparecem documentos que você pode ler. O conteúdo de PDF, texto, CSV e XML é indexado no envio; a pesquisa fica registrada na trilha.</p>
      {resultado && <div className="tabela"><table><thead><tr><th>Documento</th><th>Tipo / área</th><th>Sigilo</th><th>Estado</th><th>Versão</th><th>Criado</th><th>Trecho</th></tr></thead>
        <tbody>{resultado.map(d => <tr key={d.id}><td>#{d.id} {d.titulo}<br /><small>{d.tags}</small></td><td>{d.tipo} / {d.area || '—'}</td><td>{d.classificacao}</td><td><Situacao s={d.estado} /></td><td>{d.versao_publicada ?? d.versao_atual}</td><td>{dataBR(d.criado_em)}</td><td><small>{d.trecho}</small>
          {pode('DOC_DOCUMENTOS', 'baixar') && d.versao_atual > 0 && d.estado !== 'DESCARTADO' && <button className="pequeno" onClick={() => executar(() => baixar(`/documentos/${d.id}/versoes/${d.versao_publicada ?? d.versao_atual}/arquivo`))}>Baixar</button>}</td></tr>)}</tbody></table>
        {!resultado.length && <p className="vazio">Nenhum documento encontrado.</p>}</div>}</>}
    {aba === 'trilha' && <>
      <form className="filtros" onSubmit={e => { e.preventDefault(); buscarTrilha() }}>
        <label>Documento (id)<input type="number" value={t.documento_id} onChange={e => setT({ ...t, documento_id: e.target.value })} /></label>
        <label>Usuário (id)<input type="number" value={t.usuario_id} onChange={e => setT({ ...t, usuario_id: e.target.value })} /></label>
        <label>Origem<select value={t.recurso} onChange={e => setT({ ...t, recurso: e.target.value })}><option value="">Todas</option>{['DOCUMENTO', 'FISCAL', 'ASSINATURA', 'PESQUISA'].map(s => <option key={s}>{s}</option>)}</select></label>
        <label>Operação<input value={t.operacao} onChange={e => setT({ ...t, operacao: e.target.value.toUpperCase() })} /></label>
        <label>Resultado<select value={t.resultado} onChange={e => setT({ ...t, resultado: e.target.value })}><option value="">Todos</option><option>PERMITIDO</option><option>NEGADO</option></select></label>
        <label>De<input type="date" value={t.inicio} onChange={e => setT({ ...t, inicio: e.target.value })} /></label>
        <label>Até<input type="date" value={t.fim} onChange={e => setT({ ...t, fim: e.target.value })} /></label>
        <button disabled={ocupado}>Filtrar</button></form>
      <div className="tabela"><table><thead><tr><th>Data (UTC)</th><th>Usuário</th><th>Origem / operação</th><th>Documento / referência</th><th>Versão</th><th>Download</th><th>Permissão</th><th>IP mascarado</th></tr></thead>
        <tbody>{trilha.map(x => <tr key={x.id}><td>{quando(x.data)}</td><td>{x.usuario}</td><td>{x.recurso} / {x.operacao}</td><td>{x.documento_id ? `#${x.documento_id} ` : ''}{x.referencia}<br /><small>{x.motivo}</small></td><td>{x.versao ?? '—'}</td><td>{x.download ? 'Sim' : 'Não'}</td><td><Situacao s={x.resultado} /></td><td>{x.ip_mascarado}</td></tr>)}</tbody></table>
        {!trilha.length && <p className="vazio">Sem eventos no filtro.</p>}</div></>}
  </>
}

// ---- Repositório fiscal eletrônico (ERP-0405) -------------------------------------------------------

export function RepositorioFiscal() {
  const { pode } = useAuth()
  const { erro, ocupado, executar } = useErro()
  const [f, setF] = useState<any>({ tipo: '', chave: '', cnpj: '', inicio: '', fim: '', situacao: '' })
  const [lista, setLista] = useState<any[]>([])
  const [det, setDet] = useState<any>(null)
  const carregar = () => executar(async () => setLista(await api(`/documentos/fiscal?${Object.entries(f).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&')}`)))
  useEffect(() => { carregar() }, [])
  const base = (d: any) => `/documentos/fiscal/${d.tipo}/${d.id}`
  return <>
    <div className="topo"><h1>Repositório fiscal eletrônico</h1></div>
    {erro && <div className="erro" role="alert">{erro}</div>}
    <form className="filtros" onSubmit={e => { e.preventDefault(); carregar() }}>
      <label>Tipo<select value={f.tipo} onChange={e => setF({ ...f, tipo: e.target.value })}><option value="">Todos</option>{[['NFE', 'NF-e'], ['NFCE', 'NFC-e'], ['NFE_RECEBIDA', 'NF-e recebida'], ['NFSE', 'NFS-e'], ['CTE', 'CT-e'], ['MDFE', 'MDF-e'], ['NFE_COMPLEMENTAR', 'NF-e complementar']].map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
      <label>Chave de acesso<input value={f.chave} maxLength={44} onChange={e => setF({ ...f, chave: e.target.value })} /></label>
      <label>CNPJ/CPF<input value={f.cnpj} onChange={e => setF({ ...f, cnpj: e.target.value })} /></label>
      <label>Emissão de<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
      <label>até<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label>
      <label>Situação<input value={f.situacao} onChange={e => setF({ ...f, situacao: e.target.value.toUpperCase() })} /></label>
      <button className="primario" disabled={ocupado}>Pesquisar</button></form>
    <p className="muted">Índice somente leitura sobre os XMLs guardados pelo Fiscal, nas filiais que você acessa. Guarda legal: 5 anos a partir de 1º de janeiro do ano seguinte à emissão (CTN art. 173).</p>
    <div className="tabela"><table><thead><tr><th>Tipo</th><th>Número / chave</th><th>Emissão</th><th>Contraparte</th><th className="num">Valor</th><th>Situação / protocolo</th><th>Guarda até</th><th></th></tr></thead>
      <tbody>{lista.map(d => <tr key={`${d.tipo}-${d.id}`}><td>{d.tipo_nome}</td><td>{d.numero ?? '—'}<br /><small style={{ overflowWrap: 'anywhere' }}>{d.chave}</small></td><td>{dataBR(d.emissao)}</td><td>{d.contraparte ?? '—'}<br /><small>{d.contraparte_documento}</small></td>
        <td className="num">{d.valor != null ? brl(Number(d.valor)) : '—'}</td><td>{d.situacao}<br /><small>{d.protocolo}</small></td><td>{dataBR(d.guarda_ate)}{d.em_guarda_obrigatoria ? '' : ' (vencida)'}</td>
        <td><button className="pequeno" onClick={() => executar(async () => setDet(await api(base(d))))}>Abrir</button>
          {d.tem_xml && pode('DOC_FISCAL', 'baixar') && <button className="pequeno" onClick={() => executar(() => baixar(`${base(d)}/xml`))}>XML</button>}</td></tr>)}</tbody></table>
      {!lista.length && <p className="vazio">Nenhum documento fiscal no filtro.</p>}</div>
    {det && <Modal titulo={`${det.tipo_nome} ${det.numero ?? ''}`} onFechar={() => setDet(null)} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <div className="form">
        <p className="span4">Chave de acesso: <strong style={{ overflowWrap: 'anywhere' }}>{det.chave}</strong></p>
        <p className="span2">Emitente (filial): {det.emitente_cnpj}</p><p className="span2">Contraparte: {det.contraparte ?? '—'} {det.contraparte_documento}</p>
        <p className="span2">Situação: {det.situacao} · protocolo {det.protocolo ?? '—'}</p><p className="span2">Valor: {det.valor != null ? brl(Number(det.valor)) : '—'}</p>
        <p className="span2">Vínculo: {Object.entries(det.vinculo).filter(([, v]) => v).map(([k, v]) => `${k} ${v}`).join(' · ') || '—'}</p>
        <p className="span2">Retenção aplicável: guarda obrigatória até {dataBR(det.guarda_ate)} {det.em_guarda_obrigatoria ? '(em guarda)' : '(prazo vencido)'}</p>
        <p className="span4">SHA-256 do XML: <Hash h={det.xml_sha256} /></p>
      </div>
      {pode('DOC_FISCAL', 'baixar') && <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        {det.tem_xml && <button onClick={() => executar(() => baixar(`${base(det)}/xml`))}>Baixar XML</button>}
        {['NFE', 'NFCE'].includes(det.tipo) && <button onClick={() => executar(() => baixar(`${base(det)}/pdf`))}>Representação em PDF</button>}</div>}
      <h3>Eventos fiscais</h3>
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>Descrição</th><th>Data</th><th>Protocolo</th><th>XML do evento</th></tr></thead>
        <tbody>{det.eventos.map((e: any) => <tr key={e.id}><td>{e.tipo}</td><td>{e.descricao}</td><td>{quando(e.data)}</td><td>{e.protocolo ?? '—'}</td>
          <td>{e.tem_xml && pode('DOC_FISCAL', 'baixar') && <button className="pequeno" onClick={() => executar(() => baixar(`${base(det)}/eventos/${e.id}/xml`))}>Baixar</button>}</td></tr>)}</tbody></table>
        {!det.eventos.length && <p className="vazio">Sem eventos.</p>}</div>
    </Modal>}
  </>
}
