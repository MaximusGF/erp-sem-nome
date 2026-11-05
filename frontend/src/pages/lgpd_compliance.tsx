import { useCallback, useEffect, useState } from 'react'
import { api, baixar, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

// Governança de privacidade e compliance (Atlas ERP-0409 a 0415): bases legais, operadores, retenção e
// anonimização, RIPD, auditoria de compliance e due diligence de terceiros.

type Tipo = 'texto' | 'longo' | 'data' | 'numero' | 'bool' | 'usuario' | 'tratamento'
type Campo = { chave: string; nome: string; tipo?: Tipo; opcoes?: string[]; opcional?: boolean }
type Coluna = { chave: string; nome: string; tipo?: 'texto' | 'data' | 'numero' | 'bool' | 'tratamento'; opcoes?: string[]; opcional?: boolean }
type Aba = { nome: string; campos?: Campo[]; grade?: { chave: string; colunas: Coluna[]; novo: () => any }; especial?: 'questionario' | 'campos_retencao' }
type Acao = { caminho: string; nome: string; permissao: string; estados: string[]; perigo?: boolean; ressalvas?: boolean }
type Config = {
  entidade: string; recurso: string; titulo: string; descricao: string; rotulo: string
  colunas: [string, string][]; abas: Aba[]; acoes: Acao[]; novo: () => any; editavel: string[]; evidencias?: boolean
}

const BASES = ['CONSENTIMENTO', 'OBRIGACAO_LEGAL', 'POLITICAS_PUBLICAS', 'ESTUDOS_PESQUISA', 'EXECUCAO_CONTRATO', 'EXERCICIO_DIREITOS',
  'PROTECAO_VIDA', 'TUTELA_SAUDE', 'LEGITIMO_INTERESSE', 'PROTECAO_CREDITO', 'PREVENCAO_FRAUDE']
const MECANISMOS = ['', 'PAIS_ADEQUADO', 'CLAUSULAS_PADRAO', 'CLAUSULAS_ESPECIFICAS', 'NORMAS_CORPORATIVAS', 'SELOS_CERTIFICADOS',
  'COOPERACAO_JURIDICA', 'CONSENTIMENTO_ESPECIFICO', 'AUTORIZACAO_ANPD']
const quando = (v: string | null) => v ? new Date(`${v.slice(0, 19)}Z`).toLocaleString('pt-BR') : '—'
const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${['ATIVO', 'ATIVA', 'VALIDADO', 'APROVADO', 'APROVADO_COM_RESSALVAS', 'CONCLUIDA'].includes(s) ? 'FATURADO'
    : ['REVOGADO', 'ENCERRADO', 'REPROVADO', 'CANCELADA', 'INATIVA', 'SUSPENSO'].includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>

function useApoio() {
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [tratamentos, setTratamentos] = useState<any[]>([])
  useEffect(() => {
    api<any[]>('/lgpd/usuarios-elegiveis').then(setUsuarios).catch(() => undefined)
    api<any[]>('/lgpd/tratamentos').then(setTratamentos).catch(() => undefined)
  }, [])
  return { usuarios, tratamentos }
}

function Entrada({ c, valor, mudar, usuarios, tratamentos }: { c: Campo; valor: any; mudar: (v: any) => void; usuarios: any[]; tratamentos: any[] }) {
  if (c.tipo === 'bool') return <input type="checkbox" checked={!!valor} onChange={e => mudar(e.target.checked)} />
  if (c.opcoes) return <select value={valor ?? ''} onChange={e => mudar(e.target.value)}>{c.opcoes.map(o => <option key={o} value={o}>{o || '—'}</option>)}</select>
  if (c.tipo === 'longo') return <textarea rows={3} required={!c.opcional} value={valor ?? ''} onChange={e => mudar(e.target.value)} />
  if (c.tipo === 'usuario') return usuarios.length
    ? <select value={valor ?? ''} onChange={e => mudar(e.target.value ? Number(e.target.value) : null)}><option value="">—</option>
      {usuarios.map(u => <option key={u.id} value={u.id}>{u.nome} (#{u.id})</option>)}</select>
    : <input type="number" min={1} value={valor ?? ''} onChange={e => mudar(e.target.value ? Number(e.target.value) : null)} />
  if (c.tipo === 'tratamento') return tratamentos.length
    ? <select required={!c.opcional} value={valor ?? ''} onChange={e => mudar(e.target.value ? Number(e.target.value) : null)}><option value="">—</option>
      {tratamentos.map(t => <option key={t.id} value={t.id}>{t.processo_tratamento} ({t.estado})</option>)}</select>
    : <input type="number" min={1} required={!c.opcional} value={valor ?? ''} onChange={e => mudar(e.target.value ? Number(e.target.value) : null)} />
  return <input type={c.tipo === 'data' ? 'date' : c.tipo === 'numero' ? 'number' : 'text'} required={!c.opcional}
    value={valor ?? ''} onChange={e => mudar(c.tipo === 'numero' ? (e.target.value === '' ? '' : Number(e.target.value)) : e.target.value)} />
}

function corpo(cfg: Config, edicao: any) {
  const b: any = {}
  for (const aba of cfg.abas) {
    for (const c of aba.campos ?? []) {
      const v = edicao[c.chave]
      b[c.chave] = (c.tipo === 'data' || c.tipo === 'numero' || c.tipo === 'usuario' || c.tipo === 'tratamento') && (v === '' || v == null) ? null : v
    }
    if (aba.grade) b[aba.grade.chave] = (edicao[aba.grade.chave] ?? []).map((l: any) => {
      const linha: any = {}
      for (const col of aba.grade!.colunas) linha[col.chave] = (col.tipo === 'data' || col.tipo === 'numero' || col.tipo === 'tratamento') && (l[col.chave] === '' || l[col.chave] == null) ? null : l[col.chave]
      return linha
    })
    if (aba.especial === 'questionario') b.declaracoes = edicao.declaracoes ?? {}
    if (aba.especial === 'campos_retencao') b.campos = edicao.campos ?? []
  }
  if (edicao.id) b.versao = edicao.versao
  return b
}

function TelaCompliance({ cfg, Detalhe }: { cfg: Config; Detalhe?: (p: { d: any; atualizar: (d: any) => void; setErro: (m: string) => void }) => JSX.Element | null }) {
  const { me, pode } = useAuth()
  const { usuarios, tratamentos } = useApoio()
  const [lista, setLista] = useState<any[]>([])
  const [estado, setEstado] = useState('')
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [edicao, setEdicao] = useState<any | null>(null)
  const [aba, setAba] = useState(0)
  const [decisao, setDecisao] = useState<Acao | null>(null)
  const [motivo, setMotivo] = useState('')
  const [evidencia, setEvidencia] = useState('')
  const [ressalvas, setRessalvas] = useState('')
  const [questionario, setQuestionario] = useState<any[]>([])
  const [catalogo, setCatalogo] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const carregar = useCallback(async () => {
    try { setLista(await api(`/lgpd/${cfg.entidade}${estado ? `?estado=${encodeURIComponent(estado)}` : ''}`)) } catch (e: any) { setErro(e.message) }
  }, [cfg.entidade, estado])
  useEffect(() => { void carregar() }, [carregar])
  useEffect(() => {
    if (cfg.abas.some(a => a.especial === 'questionario')) api<any[]>('/lgpd/terceiros-questionario').then(setQuestionario).catch(() => undefined)
    if (cfg.abas.some(a => a.especial === 'campos_retencao')) api('/lgpd/retencao-catalogo').then(setCatalogo).catch(() => undefined)
  }, [cfg])
  const executar = async (fn: () => Promise<void>) => {
    setOcupado(true); setErro('')
    try { await fn(); await carregar() } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }
  const abrir = (id: number) => executar(async () => setDetalhe(await api(`/lgpd/${cfg.entidade}/${id}`)))
  const salvar = (e: React.FormEvent) => {
    e.preventDefault()
    executar(async () => {
      const item = await api(`/lgpd/${cfg.entidade}${edicao.id ? `/${edicao.id}` : ''}`, { method: edicao.id ? 'PUT' : 'POST', body: corpo(cfg, edicao) })
      setEdicao(null); setDetalhe(item)
    })
  }
  const decidir = async (e: React.FormEvent) => {
    e.preventDefault(); if (!decisao) return
    if (decisao.perigo && !(await confirmar(`Confirmar "${decisao.nome}"?`))) return
    executar(async () => {
      setDetalhe(await api(`/lgpd/${cfg.entidade}/${detalhe.id}/${decisao.caminho}`, { body: { versao: detalhe.versao, motivo, evidencia, ...(decisao.ressalvas ? { ressalvas } : {}) } }))
      setDecisao(null)
    })
  }
  const campoGrade = (g: NonNullable<Aba['grade']>, i: number, col: Coluna) => {
    const linhas = edicao[g.chave] ?? []
    const mudar = (v: any) => setEdicao({ ...edicao, [g.chave]: linhas.map((l: any, j: number) => j === i ? { ...l, [col.chave]: v } : l) })
    return <Entrada c={{ chave: col.chave, nome: col.nome, tipo: col.tipo, opcoes: col.opcoes, opcional: col.opcional }} valor={linhas[i][col.chave]} mudar={mudar} usuarios={usuarios} tratamentos={tratamentos} />
  }
  const nomeUsuario = (id: number | null) => id ? (usuarios.find(u => u.id === id)?.nome ?? `#${id}`) : '—'

  if (!pode(cfg.recurso)) return <p className="erro">Sem permissão para consultar {cfg.titulo.toLowerCase()}.</p>
  return <>
    <div className="topo"><div><h1>{cfg.titulo}</h1><p className="muted">{me.coligada.nome} · {cfg.descricao}</p></div>
      {pode(cfg.recurso, 'incluir') && <button className="primario" onClick={() => { setAba(0); setErro(''); setEdicao(cfg.novo()) }}>Novo registro</button>}</div>
    {erro && !detalhe && !edicao && <div className="erro" role="alert">{erro}</div>}
    <div className="filtros"><label>Estado<input value={estado} onChange={e => setEstado(e.target.value.toUpperCase())} placeholder="Todos" /></label>
      <button onClick={() => void carregar()}>Atualizar</button></div>
    <div className="tabela"><table><thead><tr>{cfg.colunas.map(([, n]) => <th key={n}>{n}</th>)}<th>Estado</th><th></th></tr></thead>
      <tbody>{lista.map(x => <tr key={x.id}>{cfg.colunas.map(([k]) => <td key={k}>{typeof x[k] === 'boolean' ? (x[k] ? 'Sim' : 'Não') : /^\d{4}-\d{2}-\d{2}$/.test(String(x[k] ?? '')) ? dataBR(x[k]) : String(x[k] ?? '—')}</td>)}
        <td><Situacao s={x.estado} /></td><td><button className="pequeno" onClick={() => abrir(x.id)}>Abrir</button></td></tr>)}</tbody></table>
      {!lista.length && <p className="vazio">Nenhum registro encontrado.</p>}</div>

    {detalhe && !edicao && !decisao && <Modal titulo={`${cfg.titulo} — ${detalhe[cfg.rotulo]}`} onFechar={() => setDetalhe(null)} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      <p><Situacao s={detalhe.estado} /> · versão {detalhe.versao} · criado por {nomeUsuario(detalhe.criado_por)}</p>
      <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <button onClick={() => abrir(detalhe.id)}>Recarregar</button>
        {cfg.editavel.includes(detalhe.estado) && pode(cfg.recurso, 'alterar') && <button onClick={() => { setAba(0); setEdicao(structuredClone(detalhe)) }}>Editar</button>}
        {cfg.acoes.filter(a => a.estados.includes(detalhe.estado) && pode(cfg.recurso, a.permissao)).map(a =>
          <button key={a.caminho} className={a.perigo ? 'perigo' : ''} disabled={ocupado} onClick={() => { setMotivo(''); setEvidencia(''); setRessalvas(''); setDecisao(a) }}>{a.nome}</button>)}
      </div>
      {cfg.abas.map(a => <div key={a.nome}><h3>{a.nome}</h3>
        {a.campos && <div className="form">{a.campos.map(c => <div key={c.chave} className={c.tipo === 'longo' ? 'span4' : 'span2'}><strong>{c.nome}</strong>
          <p style={{ whiteSpace: 'pre-wrap' }}>{c.tipo === 'bool' ? (detalhe[c.chave] ? 'Sim' : 'Não') : c.tipo === 'data' ? dataBR(detalhe[c.chave]) || '—'
            : c.tipo === 'usuario' ? nomeUsuario(detalhe[c.chave]) : c.tipo === 'tratamento' ? (detalhe.processo_tratamento ?? detalhe[c.chave] ?? '—') : (detalhe[c.chave] || '—')}</p></div>)}</div>}
        {a.grade && <div className="tabela"><table><thead><tr>{a.grade.colunas.map(c => <th key={c.chave}>{c.nome}</th>)}{a.grade.chave === 'riscos' && <><th>Nível</th><th>Residual</th></>}</tr></thead>
          <tbody>{(detalhe[a.grade.chave] ?? []).map((l: any, i: number) => <tr key={i}>{a.grade!.colunas.map(c => <td key={c.chave}>{c.tipo === 'bool' ? (l[c.chave] ? 'Sim' : 'Não') : c.tipo === 'data' ? dataBR(l[c.chave]) : String(l[c.chave] ?? '—')}</td>)}
            {a.grade!.chave === 'riscos' && <><td>{l.nivel}</td><td>{l.nivel_residual}</td></>}</tr>)}</tbody></table></div>}
        {a.especial === 'questionario' && <ul>{questionario.map(q => <li key={q.chave}>{q.pergunta} <strong>{detalhe.declaracoes?.[q.chave] == null ? 'Sem resposta' : detalhe.declaracoes[q.chave] ? 'Sim' : 'Não'}</strong></li>)}</ul>}
        {a.especial === 'campos_retencao' && <p>{(detalhe.campos ?? []).join(', ') || '—'}</p>}
      </div>)}
      {Detalhe && <Detalhe d={detalhe} atualizar={d => { setDetalhe(d); void carregar() }} setErro={setErro} />}
      {cfg.evidencias && <EvidenciasLgpd entidade={cfg.entidade} recurso={cfg.recurso} d={detalhe} atualizar={d => { setDetalhe(d); void carregar() }} />}
      <h3>Histórico</h3><div className="tabela"><table><thead><tr><th>Quando</th><th>Autor</th><th>Ação</th><th>Estado</th><th>Motivo</th><th>Evidência</th></tr></thead>
        <tbody>{(detalhe.historico ?? []).map((h: any) => <tr key={h.id}><td>{quando(h.ocorrido_em)}</td><td>{nomeUsuario(h.usuario_id)}</td><td>{h.acao}</td>
          <td>{h.estado_anterior ?? 'Novo'} → {h.estado_posterior}</td><td>{h.motivo}</td><td>{h.evidencia ?? '—'}</td></tr>)}</tbody></table></div>
    </Modal>}

    {edicao && <Modal titulo={`${edicao.id ? 'Editar' : 'Novo'} — ${cfg.titulo}`} onFechar={() => !ocupado && setEdicao(null)} largo>
      <form onSubmit={salvar}>{erro && <div className="erro" role="alert">{erro}</div>}
        <div className="abas">{cfg.abas.map((a, i) => <button type="button" key={a.nome} className={aba === i ? 'ativa' : ''} onClick={() => setAba(i)}>{a.nome}</button>)}</div>
        {cfg.abas.map((a, i) => i !== aba ? null : <div key={a.nome}>
          {a.campos && <div className="form">{a.campos.map(c => <label key={c.chave} className={c.tipo === 'longo' ? 'span4' : c.tipo === 'bool' ? 'span2 check' : 'span2'}>{c.nome}{c.opcional ? ' (opcional)' : ''}
            <Entrada c={c} valor={edicao[c.chave]} mudar={v => setEdicao({ ...edicao, [c.chave]: v })} usuarios={usuarios} tratamentos={tratamentos} /></label>)}</div>}
          {a.grade && <><div className="tabela"><table><thead><tr>{a.grade.colunas.map(c => <th key={c.chave}>{c.nome}</th>)}<th></th></tr></thead>
            <tbody>{(edicao[a.grade.chave] ?? []).map((_: any, li: number) => <tr key={li}>{a.grade!.colunas.map(c => <td key={c.chave}>{campoGrade(a.grade!, li, c)}</td>)}
              <td><button type="button" onClick={() => setEdicao({ ...edicao, [a.grade!.chave]: edicao[a.grade!.chave].filter((_: any, j: number) => j !== li) })}>Remover</button></td></tr>)}</tbody></table></div>
            <button type="button" onClick={() => setEdicao({ ...edicao, [a.grade!.chave]: [...(edicao[a.grade!.chave] ?? []), a.grade!.novo()] })}>Adicionar linha</button></>}
          {a.especial === 'questionario' && <div className="form">{questionario.map(q => <label key={q.chave} className="span4">{q.pergunta}
            <select value={edicao.declaracoes?.[q.chave] == null ? '' : String(edicao.declaracoes[q.chave])}
              onChange={e => setEdicao({ ...edicao, declaracoes: { ...edicao.declaracoes, [q.chave]: e.target.value === '' ? null : e.target.value === 'true' } })}>
              <option value="">Sem resposta</option><option value="true">Sim</option><option value="false">Não</option></select></label>)}</div>}
          {a.especial === 'campos_retencao' && <div className="form">{(catalogo?.campos?.[edicao.entidade] ?? []).map((c: string) => <label key={c} className="span2 check">
            <input type="checkbox" checked={(edicao.campos ?? []).includes(c)} onChange={e => setEdicao({ ...edicao, campos: e.target.checked ? [...(edicao.campos ?? []), c] : edicao.campos.filter((x: string) => x !== c) })} />{c}</label>)}
            <p className="span4 muted">Nome e documento do titular são obrigatórios para a anonimização ser efetiva.</p></div>}
        </div>)}
        <div className="botoes"><button className="primario" disabled={ocupado}>{ocupado ? 'Salvando…' : 'Salvar'}</button></div>
      </form></Modal>}

    {decisao && detalhe && <Modal titulo={decisao.nome} onFechar={() => !ocupado && setDecisao(null)}>
      <form onSubmit={decidir}>{erro && <div className="erro" role="alert">{erro}</div>}
        <div className="form">
          <label className="span4">Justificativa / parecer<textarea required minLength={5} rows={4} value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
          <label className="span4">Referência da evidência (opcional)<input maxLength={500} value={evidencia} onChange={e => setEvidencia(e.target.value)} /></label>
          {decisao.ressalvas && <label className="span4">Ressalvas (obrigatórias para risco alto ou crítico)<textarea rows={3} value={ressalvas} onChange={e => setRessalvas(e.target.value)} /></label>}
        </div><div className="botoes"><button className="primario" disabled={ocupado}>{ocupado ? 'Registrando…' : 'Registrar'}</button></div>
      </form></Modal>}
  </>
}

/** Grade de evidências com hash (usada também nos incidentes da página de privacidade). */
export function EvidenciasLgpd({ entidade, recurso, d, atualizar }: { entidade: string; recurso: string; d: any; atualizar: (d: any) => void }) {
  const { pode } = useAuth()
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [evento, setEvento] = useState('')
  const [erro, setErro] = useState('')
  const enviar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      if (!arquivo) throw new Error('Selecione o arquivo da evidência.')
      if (arquivo.size > 10 * 1024 * 1024) throw new Error('Arquivo maior que 10 MB.')
      const f = new FormData(); f.append('arquivo', arquivo); f.append('evento', evento)
      atualizar(await api(`/lgpd/${entidade}/${d.id}/evidencias`, { form: f })); setArquivo(null); setEvento('')
    } catch (err: any) { setErro(err.message) }
  }
  return <><h2>Evidências</h2>{erro && <div className="erro" role="alert">{erro}</div>}
    {pode(recurso, 'alterar') && <form className="filtros" onSubmit={enviar}>
      <label>Evento<input required minLength={3} maxLength={160} value={evento} onChange={e => setEvento(e.target.value)} /></label>
      <label>Arquivo (até 10 MB)<input type="file" required accept=".pdf,.txt,.csv,.xml,.png,.jpg,.jpeg,.docx,.xlsx" onChange={e => setArquivo(e.target.files?.[0] ?? null)} /></label>
      <button>Anexar evidência</button></form>}
    <div className="tabela"><table><thead><tr><th>Evento</th><th>Arquivo</th><th>SHA-256</th><th>Responsável</th><th>Data</th><th></th></tr></thead>
      <tbody>{(d.evidencias ?? []).map((e: any) => <tr key={e.id}><td>{e.evento}</td><td>{e.nome}</td><td style={{ maxWidth: 200, overflowWrap: 'anywhere' }}><small>{e.sha256}</small></td>
        <td>#{e.responsavel_id}</td><td>{quando(e.data)}</td>
        <td><button className="pequeno" onClick={() => baixar(`/lgpd/${entidade}/${d.id}/evidencias/${e.id}/arquivo`, { nome: e.nome }).catch(err => setErro(err.message))}>Baixar</button></td></tr>)}</tbody></table>
      {!(d.evidencias ?? []).length && <p className="vazio">Nenhuma evidência anexada.</p>}</div></>
}

// ---- 0409 bases legais e finalidade --------------------------------------------------------------------

const cfgBases: Config = {
  entidade: 'bases', recurso: 'LGPD_BASES', titulo: 'Bases legais e finalidades', rotulo: 'processo',
  descricao: 'hipótese do art. 7º (art. 11 para dado sensível), necessidade, transferência internacional e validação segregada',
  colunas: [['processo', 'Processo'], ['processo_tratamento', 'Tratamento'], ['base_legal', 'Base legal'], ['dados_sensiveis', 'Sensível']],
  editavel: ['RASCUNHO'], evidencias: true,
  novo: () => ({ tratamento_id: null, processo: '', finalidade_especifica: '', base_legal: 'EXECUCAO_CONTRATO', dados_sensiveis: false, necessidade_dados: '',
    avaliacao_legitimo_interesse: '', transferencia_internacional: false, paises: '', mecanismo_transferencia: '', responsavel_validacao_id: null, prazo_retencao: '', campos: [] }),
  abas: [
    { nome: 'Contexto corporativo', campos: [{ chave: 'tratamento_id', nome: 'Processo de tratamento', tipo: 'tratamento' }, { chave: 'responsavel_validacao_id', nome: 'Responsável pela validação', tipo: 'usuario', opcional: true }] },
    { nome: 'Identificação e operação', campos: [
      { chave: 'processo', nome: 'Processo' }, { chave: 'base_legal', nome: 'Base legal', opcoes: BASES },
      { chave: 'finalidade_especifica', nome: 'Finalidade específica', tipo: 'longo' },
      { chave: 'necessidade_dados', nome: 'Necessidade e minimização dos dados', tipo: 'longo' },
      { chave: 'dados_sensiveis', nome: 'Envolve dado sensível (art. 11)', tipo: 'bool' },
      { chave: 'avaliacao_legitimo_interesse', nome: 'Teste de balanceamento (LIA) — obrigatório para legítimo interesse', tipo: 'longo', opcional: true },
      { chave: 'transferencia_internacional', nome: 'Transferência internacional', tipo: 'bool' },
      { chave: 'paises', nome: 'Países de destino', opcional: true }, { chave: 'mecanismo_transferencia', nome: 'Mecanismo (art. 33)', opcoes: MECANISMOS }] },
    { nome: 'Fiscal e tributário', campos: [{ chave: 'prazo_retencao', nome: 'Prazo de retenção' }] },
    { nome: 'Bases', grade: { chave: 'campos', novo: () => ({ campo: '', finalidade: '', condicao: '' }), colunas: [
      { chave: 'campo', nome: 'Campo' }, { chave: 'finalidade', nome: 'Finalidade' }, { chave: 'condicao', nome: 'Condição', opcional: true }] } },
  ],
  acoes: [
    { caminho: 'enviar', nome: 'Enviar à validação', permissao: 'alterar', estados: ['RASCUNHO'] },
    { caminho: 'validar', nome: 'Validar', permissao: 'validar', estados: ['EM_VALIDACAO'] },
    { caminho: 'devolver', nome: 'Devolver para ajuste', permissao: 'validar', estados: ['EM_VALIDACAO'] },
    { caminho: 'revogar', nome: 'Revogar', permissao: 'validar', estados: ['VALIDADO'], perigo: true },
  ],
}
export const BasesLegais = () => <TelaCompliance cfg={cfgBases} />

// ---- 0410 operadores --------------------------------------------------------------------------------------

const cfgOperadores: Config = {
  entidade: 'operadores', recurso: 'LGPD_OPERADORES', titulo: 'Mapeamento de operadores', rotulo: 'prestador',
  descricao: 'operadores e suboperadores, contrato de tratamento (DPA), local de armazenamento e transferência internacional',
  colunas: [['prestador', 'Prestador'], ['cnpj', 'CNPJ/CPF'], ['local_armazenamento', 'Armazenamento'], ['dpa_vigencia_fim', 'DPA até'], ['dpa_vencido', 'DPA vencido']],
  editavel: ['RASCUNHO', 'SUSPENSO'], evidencias: true,
  novo: () => ({ prestador: '', cnpj: '', parceiro_id: null, tratamento_contratado: '', categoria_dados: '', contrato_dpa: '', documento_id: null, dpa_vigencia_fim: hoje(365),
    local_armazenamento: '', pais: 'Brasil', transferencia_internacional: false, mecanismo_transferencia: '', suboperadores: [], medidas_seguranca: '', tratamentos: [], data_revisao: hoje() }),
  abas: [
    { nome: 'Contexto corporativo', campos: [{ chave: 'data_revisao', nome: 'Data de revisão', tipo: 'data', opcional: true }, { chave: 'parceiro_id', nome: 'Parceiro no cadastro (id)', tipo: 'numero', opcional: true }] },
    { nome: 'Identificação e operação', campos: [
      { chave: 'prestador', nome: 'Prestador' }, { chave: 'cnpj', nome: 'CNPJ/CPF' },
      { chave: 'tratamento_contratado', nome: 'Tratamento contratado', tipo: 'longo' }, { chave: 'categoria_dados', nome: 'Categorias de dados', tipo: 'longo' },
      { chave: 'contrato_dpa', nome: 'Contrato DPA (referência)', opcional: true }, { chave: 'documento_id', nome: 'Documento do DPA na biblioteca (id)', tipo: 'numero', opcional: true },
      { chave: 'dpa_vigencia_fim', nome: 'Vigência do DPA até', tipo: 'data', opcional: true },
      { chave: 'local_armazenamento', nome: 'Local de armazenamento' }, { chave: 'pais', nome: 'País' },
      { chave: 'transferencia_internacional', nome: 'Transferência internacional', tipo: 'bool' }, { chave: 'mecanismo_transferencia', nome: 'Mecanismo (art. 33)', opcoes: MECANISMOS },
      { chave: 'medidas_seguranca', nome: 'Medidas de segurança', tipo: 'longo', opcional: true }] },
    { nome: 'Suboperadores', grade: { chave: 'suboperadores', novo: () => ({ nome: '', pais: 'Brasil', servico: '', autorizado: false }), colunas: [
      { chave: 'nome', nome: 'Nome' }, { chave: 'pais', nome: 'País' }, { chave: 'servico', nome: 'Serviço' }, { chave: 'autorizado', nome: 'Autorizado', tipo: 'bool' }] } },
    { nome: 'Tratamentos', grade: { chave: 'tratamentos', novo: () => ({ tratamento_id: null, finalidade: '', dados: '', acesso: '', retencao: '' }), colunas: [
      { chave: 'tratamento_id', nome: 'Tratamento', tipo: 'tratamento' }, { chave: 'finalidade', nome: 'Finalidade' }, { chave: 'dados', nome: 'Dados' },
      { chave: 'acesso', nome: 'Acesso' }, { chave: 'retencao', nome: 'Retenção' }] } },
  ],
  acoes: [
    { caminho: 'ativar', nome: 'Ativar', permissao: 'ativar', estados: ['RASCUNHO', 'SUSPENSO'] },
    { caminho: 'suspender', nome: 'Suspender', permissao: 'ativar', estados: ['ATIVO'] },
    { caminho: 'encerrar', nome: 'Encerrar', permissao: 'ativar', estados: ['ATIVO', 'SUSPENSO'], perigo: true },
  ],
}
export const Operadores = () => <TelaCompliance cfg={cfgOperadores} />

// ---- 0412 retenção e anonimização ---------------------------------------------------------------------------

function DetalheRetencao({ d, atualizar, setErro }: { d: any; atualizar: (d: any) => void; setErro: (m: string) => void }) {
  const { pode } = useAuth()
  const [execucao, setExecucao] = useState<any | null>(null)
  const [confirmacao, setConfirmacao] = useState('')
  const [motivo, setMotivo] = useState('')
  const simulacao = (d.execucoes ?? []).find((e: any) => e.modo === 'SIMULACAO')
  const rodar = async (caminho: string, body: any) => {
    try { setErro(''); atualizar(await api(`/lgpd/retencao/${d.id}/${caminho}`, { body })); setMotivo(''); setConfirmacao('') } catch (e: any) { setErro(e.message) }
  }
  return <>
    <h3>Jobs de retenção</h3>
    {pode('LGPD_RETENCAO', 'executar') && d.estado === 'ATIVA' && <div className="form">
      <label className="span4">Justificativa<input minLength={5} value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
      <div className="span2 botoes"><button onClick={() => rodar('simular', { versao: d.versao, motivo })}>Simular (dry-run)</button></div>
      {d.acao_expirado === 'ANONIMIZAR' && simulacao && <><label className="span2">Digite ANONIMIZAR para confirmar<input value={confirmacao} onChange={e => setConfirmacao(e.target.value)} /></label>
        <div className="span4 botoes"><button className="perigo" disabled={confirmacao !== 'ANONIMIZAR'} onClick={async () => {
          if (await confirmar(`Anonimizar de forma irreversível os registros elegíveis da simulação #${simulacao.id}?`)) void rodar('executar', { versao: d.versao, simulacao_id: simulacao.id, confirmacao, motivo })
        }}>Executar anonimização da simulação #{simulacao.id}</button></div></>}
    </div>}
    <div className="tabela"><table><thead><tr><th>Execução</th><th>Modo</th><th>Data</th><th>Candidatos</th><th>Elegíveis</th><th>Anonimizados</th><th>Bloqueados</th><th></th></tr></thead>
      <tbody>{(d.execucoes ?? []).map((e: any) => <tr key={e.id}><td>#{e.id}</td><td>{e.modo}</td><td>{quando(e.data)}</td><td>{e.candidatos}</td><td>{e.elegiveis}</td>
        <td>{e.anonimizados}</td><td>{e.bloqueados}</td><td><button className="pequeno" onClick={() => setExecucao(e)}>Itens</button></td></tr>)}</tbody></table></div>
    {execucao && <><h4>Execução #{execucao.id} · log SHA-256 <small>{execucao.hash_log}</small></h4>
      <div className="tabela"><table><thead><tr><th>Registro</th><th>Resultado</th><th>Motivo</th></tr></thead>
        <tbody>{execucao.itens.map((i: any) => <tr key={i.registro_id}><td>{i.referencia}</td><td>{i.resultado}</td><td>{i.motivo || '—'}</td></tr>)}</tbody></table></div></>}
  </>
}

const cfgRetencao: Config = {
  entidade: 'retencao', recurso: 'LGPD_RETENCAO', titulo: 'Retenção e anonimização', rotulo: 'nome',
  descricao: 'prazo de guarda por classe de dado, simulação obrigatória e pseudonimização irreversível com log',
  colunas: [['nome', 'Regra'], ['entidade', 'Entidade'], ['prazo_meses', 'Prazo (meses)'], ['acao_expirado', 'Ação ao expirar']],
  editavel: ['RASCUNHO', 'INATIVA'],
  novo: () => ({ nome: '', tratamento_id: null, entidade: 'PARCEIRO', classificacao_dado: '', base_guarda: '', prazo_meses: 60, evento_inicio: 'INATIVACAO',
    acao_expirado: 'ANONIMIZAR', anonimizacao_tecnica: 'PSEUDONIMIZACAO_IRREVERSIVEL', campos: ['nome', 'cpf_cnpj'], exclusao_permitida: false }),
  abas: [
    { nome: 'Contexto corporativo', campos: [{ chave: 'tratamento_id', nome: 'Processo de tratamento', tipo: 'tratamento', opcional: true }] },
    { nome: 'Identificação e operação', campos: [
      { chave: 'nome', nome: 'Nome da regra' }, { chave: 'entidade', nome: 'Entidade', opcoes: ['PARCEIRO', 'FUNCIONARIO'] },
      { chave: 'classificacao_dado', nome: 'Classificação do dado' }, { chave: 'base_guarda', nome: 'Base da guarda' },
      { chave: 'prazo_meses', nome: 'Prazo (meses)', tipo: 'numero' }, { chave: 'evento_inicio', nome: 'Início da contagem', opcoes: ['INATIVACAO', 'DESLIGAMENTO'] },
      { chave: 'acao_expirado', nome: 'Ação ao expirar', opcoes: ['ANONIMIZAR', 'REVISAR'] },
      { chave: 'anonimizacao_tecnica', nome: 'Técnica', opcoes: ['PSEUDONIMIZACAO_IRREVERSIVEL', 'SUPRESSAO', 'GENERALIZACAO'] },
      { chave: 'exclusao_permitida', nome: 'Exclusão física permitida pela política', tipo: 'bool' }] },
    { nome: 'Campos anonimizados', especial: 'campos_retencao' },
  ],
  acoes: [
    { caminho: 'ativar', nome: 'Ativar', permissao: 'ativar', estados: ['RASCUNHO', 'INATIVA'] },
    { caminho: 'inativar', nome: 'Inativar', permissao: 'ativar', estados: ['ATIVA'] },
  ],
}
export const RetencaoAnonimizacao = () => <TelaCompliance cfg={cfgRetencao} Detalhe={DetalheRetencao} />

// ---- 0413 RIPD ----------------------------------------------------------------------------------------------

const cfgRipd: Config = {
  entidade: 'ripds', recurso: 'LGPD_RIPD', titulo: 'Relatório de impacto (RIPD)', rotulo: 'processo',
  descricao: 'riscos com probabilidade × impacto, medidas e prazos, parecer do encarregado e aprovação segregada',
  colunas: [['processo', 'Processo'], ['processo_tratamento', 'Tratamento'], ['nivel_residual', 'Risco residual']],
  editavel: ['RASCUNHO'], evidencias: true,
  novo: () => ({ tratamento_id: null, processo: '', dados_tratados: '', necessidade: '', riscos: [], mitigacao: '', responsavel_id: null, encarregado_id: null }),
  abas: [
    { nome: 'Contexto corporativo', campos: [{ chave: 'tratamento_id', nome: 'Processo de tratamento', tipo: 'tratamento' },
      { chave: 'responsavel_id', nome: 'Responsável', tipo: 'usuario', opcional: true }, { chave: 'encarregado_id', nome: 'Encarregado (DPO)', tipo: 'usuario', opcional: true }] },
    { nome: 'Identificação e operação', campos: [
      { chave: 'processo', nome: 'Processo' }, { chave: 'dados_tratados', nome: 'Dados tratados', tipo: 'longo' },
      { chave: 'necessidade', nome: 'Necessidade e proporcionalidade', tipo: 'longo' }, { chave: 'mitigacao', nome: 'Mitigação geral', tipo: 'longo', opcional: true }] },
    { nome: 'Riscos', grade: { chave: 'riscos', novo: () => ({ risco: '', probabilidade: 3, impacto: 3, medida: '', prazo: '', evidencia: '', probabilidade_residual: '', impacto_residual: '' }), colunas: [
      { chave: 'risco', nome: 'Risco' }, { chave: 'probabilidade', nome: 'Prob. (1-5)', tipo: 'numero' }, { chave: 'impacto', nome: 'Impacto (1-5)', tipo: 'numero' },
      { chave: 'medida', nome: 'Medida', opcional: true }, { chave: 'prazo', nome: 'Prazo', tipo: 'data', opcional: true }, { chave: 'evidencia', nome: 'Evidência', opcional: true },
      { chave: 'probabilidade_residual', nome: 'Prob. residual', tipo: 'numero', opcional: true }, { chave: 'impacto_residual', nome: 'Impacto residual', tipo: 'numero', opcional: true }] } },
  ],
  acoes: [
    { caminho: 'enviar', nome: 'Enviar ao encarregado', permissao: 'alterar', estados: ['RASCUNHO'] },
    { caminho: 'parecer', nome: 'Registrar parecer do encarregado', permissao: 'parecer', estados: ['EM_PARECER'] },
    { caminho: 'aprovar', nome: 'Aprovar RIPD', permissao: 'aprovar', estados: ['AGUARDANDO_APROVACAO'] },
    { caminho: 'reprovar', nome: 'Reprovar e devolver', permissao: 'aprovar', estados: ['AGUARDANDO_APROVACAO'] },
    { caminho: 'revisar', nome: 'Reabrir para revisão', permissao: 'alterar', estados: ['APROVADO'] },
  ],
}
const DetalheRipd = ({ d }: { d: any }) => <>
  <h3>Parecer e aprovação</h3>
  <p>Parecer do encarregado: {d.parecer_encarregado ? `${d.parecer_encarregado} (${quando(d.parecer_em)})` : 'pendente'}</p>
  <p>Decisão: {d.decisao ?? 'pendente'}{d.aprovado_em ? ` · aprovado em ${quando(d.aprovado_em)} · risco residual ${d.nivel_residual}` : ''}</p>
</>
export const RelatorioImpacto = () => <TelaCompliance cfg={cfgRipd} Detalhe={DetalheRipd} />

// ---- 0414 auditoria de compliance --------------------------------------------------------------------------

function DetalheAuditoria({ d, atualizar, setErro }: { d: any; atualizar: (d: any) => void; setErro: (m: string) => void }) {
  const { pode } = useAuth()
  const [teste, setTeste] = useState<any | null>(null)
  const [modo, setModo] = useState<'resultado' | 'remediar'>('resultado')
  const enviar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      setErro('')
      const corpo = modo === 'resultado'
        ? { versao: d.versao, resultado: teste.resultado, data_teste: teste.data_teste, achado: teste.achado, evidencia: teste.evidencia, plano_remediacao: teste.plano_remediacao, prazo: teste.prazo || null }
        : { versao: d.versao, motivo: teste.motivo, evidencia: teste.evidencia }
      atualizar(await api(`/lgpd/auditorias/${d.id}/testes/${teste.id}/${modo}`, { body: corpo })); setTeste(null)
    } catch (err: any) { setErro(err.message) }
  }
  const pode_ = pode('LGPD_AUDITORIAS', 'executar')
  return <>
    <h3>Testes de controle</h3>
    <div className="tabela"><table><thead><tr><th>Controle</th><th>Procedimento</th><th>Resultado</th><th>Achado / plano</th><th>Evidência</th><th></th></tr></thead>
      <tbody>{(d.testes ?? []).map((t: any) => <tr key={t.id}><td>{t.controle}</td><td>{t.procedimento}</td><td>{t.resultado}{t.data_teste ? ` · ${dataBR(t.data_teste)}` : ''}</td>
        <td>{t.achado || '—'}{t.plano_remediacao ? <p className="muted">{t.plano_remediacao} (até {dataBR(t.prazo)})</p> : null}{t.remediado ? <p>Remediado: {t.evidencia_remediacao}</p> : null}</td>
        <td>{t.evidencia || '—'}</td>
        <td>{pode_ && d.estado === 'EM_EXECUCAO' && <button className="pequeno" onClick={() => { setModo('resultado'); setTeste({ ...t, resultado: t.resultado === 'PENDENTE' ? 'EFETIVO' : t.resultado, data_teste: t.data_teste ?? hoje(), prazo: t.prazo ?? '' }) }}>Registrar resultado</button>}
          {pode_ && ['EM_EXECUCAO', 'EM_REMEDIACAO'].includes(d.estado) && t.resultado === 'DEFICIENTE' && !t.remediado &&
            <button className="pequeno" onClick={() => { setModo('remediar'); setTeste({ ...t, motivo: '', evidencia: '' }) }}>Remediar</button>}</td></tr>)}</tbody></table></div>
    {d.resultado && <p>Resultado: <strong>{d.resultado}</strong> · {d.parecer_final}</p>}
    {teste && <Modal titulo={`${modo === 'resultado' ? 'Resultado do teste' : 'Remediação'} — ${teste.controle}`} onFechar={() => setTeste(null)}>
      <form className="form" onSubmit={enviar}>
        {modo === 'resultado' ? <>
          <label className="span2">Resultado<select value={teste.resultado} onChange={e => setTeste({ ...teste, resultado: e.target.value })}>{['EFETIVO', 'DEFICIENTE', 'NAO_APLICAVEL'].map(o => <option key={o}>{o}</option>)}</select></label>
          <label className="span2">Data do teste<input type="date" required value={teste.data_teste} onChange={e => setTeste({ ...teste, data_teste: e.target.value })} /></label>
          <label className="span4">Evidência<input value={teste.evidencia} onChange={e => setTeste({ ...teste, evidencia: e.target.value })} /></label>
          <label className="span4">Achado<textarea rows={2} value={teste.achado} onChange={e => setTeste({ ...teste, achado: e.target.value })} /></label>
          <label className="span4">Plano de remediação<textarea rows={2} value={teste.plano_remediacao} onChange={e => setTeste({ ...teste, plano_remediacao: e.target.value })} /></label>
          <label className="span2">Prazo<input type="date" value={teste.prazo} onChange={e => setTeste({ ...teste, prazo: e.target.value })} /></label>
        </> : <>
          <label className="span4">Ação executada<textarea required minLength={5} rows={3} value={teste.motivo} onChange={e => setTeste({ ...teste, motivo: e.target.value })} /></label>
          <label className="span4">Evidência da remediação<input required value={teste.evidencia} onChange={e => setTeste({ ...teste, evidencia: e.target.value })} /></label>
        </>}
        <div className="span4 botoes"><button className="primario">Registrar</button></div>
      </form></Modal>}
  </>
}

const cfgAuditorias: Config = {
  entidade: 'auditorias', recurso: 'LGPD_AUDITORIAS', titulo: 'Auditoria de compliance', rotulo: 'titulo',
  descricao: 'plano, testes de controle, achados, evidências, remediação e parecer final',
  colunas: [['codigo', 'Código'], ['titulo', 'Título'], ['normativo', 'Normativo'], ['data_inicio', 'Início'], ['resultado', 'Resultado']],
  editavel: ['PLANEJADA'], evidencias: true,
  novo: () => ({ codigo: '', titulo: '', normativo: 'LGPD', escopo: '', responsavel_id: null, data_inicio: hoje(), data_fim: '', testes: [] }),
  abas: [
    { nome: 'Contexto corporativo', campos: [{ chave: 'responsavel_id', nome: 'Responsável', tipo: 'usuario', opcional: true },
      { chave: 'data_inicio', nome: 'Início', tipo: 'data' }, { chave: 'data_fim', nome: 'Fim previsto', tipo: 'data', opcional: true }] },
    { nome: 'Identificação e operação', campos: [{ chave: 'codigo', nome: 'Código' }, { chave: 'titulo', nome: 'Título' },
      { chave: 'normativo', nome: 'Normativo', opcoes: ['LGPD', 'ANTICORRUPCAO', 'ISO27001', 'INTERNO'] }, { chave: 'escopo', nome: 'Escopo', tipo: 'longo' }] },
    { nome: 'Testes', grade: { chave: 'testes', novo: () => ({ controle: '', procedimento: '' }), colunas: [{ chave: 'controle', nome: 'Controle' }, { chave: 'procedimento', nome: 'Procedimento' }] } },
  ],
  acoes: [
    { caminho: 'iniciar', nome: 'Iniciar execução', permissao: 'executar', estados: ['PLANEJADA'] },
    { caminho: 'remediacao', nome: 'Encerrar testes e abrir remediação', permissao: 'executar', estados: ['EM_EXECUCAO'] },
    { caminho: 'concluir', nome: 'Concluir com parecer final', permissao: 'concluir', estados: ['EM_EXECUCAO', 'EM_REMEDIACAO'] },
    { caminho: 'cancelar', nome: 'Cancelar', permissao: 'alterar', estados: ['PLANEJADA', 'EM_EXECUCAO'], perigo: true },
  ],
}
export const AuditoriaCompliance = () => <TelaCompliance cfg={cfgAuditorias} Detalhe={DetalheAuditoria} />

// ---- 0415 anticorrupção e terceiros -------------------------------------------------------------------------

function DetalheTerceiro({ d, atualizar, setErro }: { d: any; atualizar: (d: any) => void; setErro: (m: string) => void }) {
  const { pode } = useAuth()
  const [nome, setNome] = useState('')
  const [evidencia, setEvidencia] = useState('')
  return <>
    <h3>Score e ciência</h3>
    <p>Score {d.score}/100 · risco <strong>{d.risco_terceiro}</strong>{d.validade ? ` · aprovação válida até ${dataBR(d.validade)}${d.vencido ? ' (VENCIDA)' : ''}` : ''}</p>
    {d.ressalvas && <p>Ressalvas: {d.ressalvas}</p>}
    <p>Ciência da política anticorrupção: {d.ciencia_em ? `${d.ciencia_nome} em ${quando(d.ciencia_em)} · ${d.ciencia_evidencia}` : 'pendente'}</p>
    {pode('LGPD_TERCEIROS', 'alterar') && ['RASCUNHO', 'EM_ANALISE'].includes(d.estado) && <form className="filtros" onSubmit={async e => {
      e.preventDefault()
      try { setErro(''); atualizar(await api(`/lgpd/terceiros/${d.id}/ciencia`, { body: { versao: d.versao, nome, evidencia } })) } catch (err: any) { setErro(err.message) }
    }}>
      <label>Quem deu ciência<input required minLength={3} value={nome} onChange={e => setNome(e.target.value)} /></label>
      <label>Evidência (termo)<input required minLength={3} value={evidencia} onChange={e => setEvidencia(e.target.value)} /></label>
      <button>Registrar ciência</button></form>}
  </>
}

const cfgTerceiros: Config = {
  entidade: 'terceiros', recurso: 'LGPD_TERCEIROS', titulo: 'Política anticorrupção e terceiros', rotulo: 'terceiro',
  descricao: 'due diligence com questionário, listas de restrição (CEIS/CNEP), score de risco, ciência e aprovação segregada',
  colunas: [['terceiro', 'Terceiro'], ['cnpj_cpf', 'CNPJ/CPF'], ['tipo_relacao', 'Relação'], ['score', 'Score'], ['risco_terceiro', 'Risco'], ['validade', 'Válida até']],
  editavel: ['RASCUNHO'], evidencias: true,
  novo: () => ({ terceiro: '', cnpj_cpf: '', parceiro_id: null, tipo_relacao: 'FORNECEDOR', beneficiario_final: '', declaracoes: {}, listas_restricao: [
    { lista: 'CEIS', consultada_em: hoje(), resultado: 'NADA_CONSTA', fonte: 'Portal da Transparência' },
    { lista: 'CNEP', consultada_em: hoje(), resultado: 'NADA_CONSTA', fonte: 'Portal da Transparência' }], avaliacoes: [] }),
  abas: [
    { nome: 'Contexto corporativo', campos: [{ chave: 'parceiro_id', nome: 'Parceiro no cadastro (id)', tipo: 'numero', opcional: true },
      { chave: 'tipo_relacao', nome: 'Tipo de relação', opcoes: ['FORNECEDOR', 'PRESTADOR', 'REPRESENTANTE', 'DISTRIBUIDOR', 'CONSULTOR', 'PARCEIRO_COMERCIAL'] }] },
    { nome: 'Identificação e operação', campos: [{ chave: 'terceiro', nome: 'Terceiro' }, { chave: 'cnpj_cpf', nome: 'CNPJ/CPF' },
      { chave: 'beneficiario_final', nome: 'Beneficiário final', tipo: 'longo' }] },
    { nome: 'Declarações', especial: 'questionario' },
    { nome: 'Listas de restrição', grade: { chave: 'listas_restricao', novo: () => ({ lista: 'CEPIM', consultada_em: hoje(), resultado: 'NADA_CONSTA', fonte: '' }), colunas: [
      { chave: 'lista', nome: 'Lista', opcoes: ['CEIS', 'CNEP', 'CEPIM', 'OFAC', 'ONU', 'OUTRA'] }, { chave: 'consultada_em', nome: 'Consultada em', tipo: 'data' },
      { chave: 'resultado', nome: 'Resultado', opcoes: ['NADA_CONSTA', 'CONSTA'] }, { chave: 'fonte', nome: 'Fonte' }] } },
    { nome: 'Avaliações', grade: { chave: 'avaliacoes', novo: () => ({ criterio: '', resultado: 'ADEQUADO', fonte: '', data: hoje() }), colunas: [
      { chave: 'criterio', nome: 'Critério' }, { chave: 'resultado', nome: 'Resultado', opcoes: ['ADEQUADO', 'ATENCAO', 'INADEQUADO'] },
      { chave: 'fonte', nome: 'Fonte' }, { chave: 'data', nome: 'Data', tipo: 'data' }] } },
  ],
  acoes: [
    { caminho: 'enviar', nome: 'Enviar à análise de compliance', permissao: 'alterar', estados: ['RASCUNHO'] },
    { caminho: 'aprovar', nome: 'Aprovar', permissao: 'aprovar', estados: ['EM_ANALISE'], ressalvas: true },
    { caminho: 'reprovar', nome: 'Reprovar', permissao: 'aprovar', estados: ['EM_ANALISE'], perigo: true },
    { caminho: 'reavaliar', nome: 'Reabrir para reavaliação', permissao: 'alterar', estados: ['APROVADO', 'APROVADO_COM_RESSALVAS', 'REPROVADO'] },
  ],
}
export const TerceirosAnticorrupcao = () => <TelaCompliance cfg={cfgTerceiros} Detalhe={DetalheTerceiro} />
