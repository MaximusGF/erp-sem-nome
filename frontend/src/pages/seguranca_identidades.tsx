// claude-1 — lane B: segurança e identidades (ERP-0358 a ERP-0368) e a tela genérica usada também na administração técnica.
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, apiLista, baixar, dataBR, setToken } from '../api'
import Modal from '../components/Modal'
import Paginador, { TAMANHO_PAGINA } from '../components/Paginador'
import { confirmar as confirmarDialogo, pedirTexto } from '../components/Dialogo'

export const rotulo = (s?: string | null) => (s ?? '').replaceAll('_', ' ').toLowerCase().replace(/^./, c => c.toUpperCase())
export const dataHora = (s?: string | null) => (s ? `${dataBR(s)} ${String(s).slice(11, 16)}` : '')
const VERDES = ['ATIVA', 'ATIVO', 'APROVADA', 'APROVADO', 'CONCEDIDA', 'CONCLUIDA', 'ENCERRADO', 'EXECUTADO', 'SUCESSO', 'OK',
  'IMPLANTADA', 'RESOLVIDO', 'FECHADO', 'CONFERIDO', 'ENCERRADA', 'CONTIDO', 'ERRADICADO']
const VERMELHOS = ['REVOGADA', 'REVOGADO', 'REPROVADA', 'CANCELADA', 'CANCELADO', 'EXPIRADA', 'EXPIRADO', 'INATIVA', 'INATIVO',
  'FALHA', 'ERRO', 'REVERTIDA', 'CRITICO', 'CRITICA', 'FORA']

export function Status({ s }: { s?: string | null }) {
  if (!s) return null
  const cor = VERDES.includes(s) ? 'FATURADO' : VERMELHOS.includes(s) ? 'CANCELADO' : 'ABERTO'
  return <span className={`status ${cor}`}>{rotulo(s)}</span>
}

export function useLista(caminho: string | null) {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(async () => {
    if (!caminho) return
    try { const r = await api(caminho); setLista(Array.isArray(r) ? r : []); setErro('') } catch (e: any) { setErro(e.message) }
  }, [caminho])
  useEffect(() => { carregar() }, [carregar])
  return { lista, carregar, erro }
}

function useOpcoes(caminho: string | null) {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { if (caminho) api(caminho).then(r => setLista(Array.isArray(r) ? r : [])).catch(() => setLista([])) }, [caminho])
  return lista
}

// ---- tela genérica dirigida por esquema ----------------------------------------------------------------

export type Campo = {
  k: string; r: string; t?: 'text' | 'number' | 'date' | 'datetime' | 'check' | 'select' | 'textarea' | 'usuario' | 'perfil' | 'password'
  op?: (string | [string, string])[]; span?: 1 | 2 | 3 | 4; req?: boolean; so?: 'novo' | 'edicao'; ro?: boolean
}
export type Coluna = { k: string; r: string; t?: 'text' | 'number' | 'date' | 'check' | 'select'; op?: string[] }
export type Acao = {
  rotulo: string; caminho: (r: any) => string; quando?: (r: any) => boolean; motivo?: string; confirmar?: string
  body?: (r: any) => any; perigo?: boolean; campoMotivo?: string
}
export type Def = {
  titulo: string; base: string; lista?: string; colunas: [string, string, ((r: any) => any)?][]
  secoes: { titulo: string; campos: Campo[] }[]; grades?: { k: string; titulo: string; colunas: Coluna[]; nova: () => any; ro?: boolean }[]
  acoes?: Acao[]; novo?: () => any; editavel?: (r: any) => boolean; preparar?: (f: any) => any
  extra?: (r: any, recarregar: () => void, setErro: (m: string) => void) => React.ReactNode
  filtros?: { k: string; r: string; op: string[] }[]; descricao?: string; semNovo?: boolean; semConsulta?: boolean
}

const opcoesDe = (op: Campo['op']) => (op ?? []).map(o => (Array.isArray(o) ? o : [o, rotulo(o)]) as [string, string])

function CampoForm({ c, valor, set, usuarios, perfis, desabilitado }: { c: Campo; valor: any; set: (v: any) => void; usuarios: any[]; perfis: any[]; desabilitado: boolean }) {
  const span = `span${c.span ?? (c.t === 'textarea' ? 4 : 1)}`
  if (c.t === 'check') return <label className={`${span} check`}><input type="checkbox" disabled={desabilitado} checked={!!valor} onChange={e => set(e.target.checked)} />{c.r}</label>
  let controle: React.ReactNode
  if (c.t === 'textarea') controle = <textarea rows={3} disabled={desabilitado} required={c.req} value={valor ?? ''} onChange={e => set(e.target.value)} />
  else if (c.t === 'select') controle = <select disabled={desabilitado} required={c.req} value={valor ?? ''} onChange={e => set(e.target.value)}><option value="" />{opcoesDe(c.op).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>
  else if (c.t === 'usuario') controle = usuarios.length
    ? <select disabled={desabilitado} required={c.req} value={valor ?? ''} onChange={e => set(e.target.value ? Number(e.target.value) : null)}><option value="" />{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome} ({u.email})</option>)}</select>
    : <input type="number" disabled={desabilitado} required={c.req} value={valor ?? ''} onChange={e => set(e.target.value ? Number(e.target.value) : null)} />
  else if (c.t === 'perfil') controle = <select disabled={desabilitado} required={c.req} value={valor ?? ''} onChange={e => set(e.target.value ? Number(e.target.value) : null)}><option value="" />{perfis.map(p => <option key={p.id} value={p.id}>{p.sistema} · {p.codigo} — {p.nome}</option>)}</select>
  else if (c.t === 'datetime') controle = <input type="datetime-local" disabled={desabilitado} required={c.req} value={valor ? String(valor).slice(0, 16) : ''} onChange={e => set(e.target.value || null)} />
  else controle = <input type={c.t ?? 'text'} step={c.t === 'number' ? 'any' : undefined} disabled={desabilitado} required={c.req} value={valor ?? ''}
    onChange={e => set(c.t === 'number' ? (e.target.value === '' ? null : Number(e.target.value)) : c.t === 'date' ? e.target.value || null : e.target.value)} />
  return <label className={span}>{c.r}{controle}</label>
}

export function GradeEditavel({ titulo, linhas, colunas, onChange, nova, ro }: { titulo: string; linhas: any[]; colunas: Coluna[]; onChange: (l: any[]) => void; nova: () => any; ro?: boolean }) {
  const alterar = (i: number, k: string, v: any) => onChange(linhas.map((l, n) => (n === i ? { ...l, [k]: v } : l)))
  return (
    <div className="span4">
      <h3>{titulo}</h3>
      <div className="tabela"><table>
        <thead><tr>{colunas.map(c => <th key={c.k}>{c.r}</th>)}{!ro && <th />}</tr></thead>
        <tbody>{linhas.map((l, i) => (
          <tr key={i}>{colunas.map(c => <td key={c.k}>{ro ? (c.t === 'check' ? (l[c.k] ? 'Sim' : 'Não') : String(l[c.k] ?? ''))
            : c.t === 'check' ? <input type="checkbox" checked={!!l[c.k]} onChange={e => alterar(i, c.k, e.target.checked)} />
              : c.t === 'select' ? <select value={l[c.k] ?? ''} onChange={e => alterar(i, c.k, e.target.value)}><option value="" />{(c.op ?? []).map(o => <option key={o} value={o}>{rotulo(o)}</option>)}</select>
                : <input type={c.t ?? 'text'} value={l[c.k] ?? ''} onChange={e => alterar(i, c.k, c.t === 'number' ? (e.target.value === '' ? null : Number(e.target.value)) : e.target.value)} />}</td>)}
            {!ro && <td><button type="button" className="pequeno perigo" onClick={() => onChange(linhas.filter((_, n) => n !== i))}>Remover</button></td>}</tr>))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Nenhuma linha.</div>}</div>
      {!ro && <button type="button" className="pequeno" onClick={() => onChange([...linhas, nova()])}>Adicionar linha</button>}
    </div>
  )
}

function limpar(def: Def, f: any) {
  const corpo: any = {}
  def.secoes.flatMap(s => s.campos).forEach(c => { if (!c.ro && f[c.k] !== undefined) corpo[c.k] = f[c.k] === '' && c.t !== 'text' && c.t !== 'textarea' ? null : f[c.k] })
  ;(def.grades ?? []).filter(g => !g.ro).forEach(g => { corpo[g.k] = f[g.k] ?? [] })
  return def.preparar ? def.preparar({ ...f, ...corpo }) : corpo
}

/** Lista paginada no servidor (X-Total-Count); rotas sem paginação ignoram limite/offset e mostram tudo. */
function useListaPaginada(caminho: string) {
  const [lista, setLista] = useState<any[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [erro, setErro] = useState('')
  const carregar = useCallback(async () => {
    try { const p = await apiLista(caminho, { limite: TAMANHO_PAGINA, offset }); setLista(Array.isArray(p.itens) ? p.itens : []); setTotal(p.total); setErro('') } catch (e: any) { setErro(e.message) }
  }, [caminho, offset])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { setOffset(0) }, [caminho])
  return { lista, carregar, erro, total, offset, setOffset }
}

export function TelaCrud({ def }: { def: Def }) {
  const [filtro, setFiltro] = useState<Record<string, string>>({})
  const qs = Object.entries(filtro).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&')
  const { lista, carregar, erro: erroLista, total, offset, setOffset } = useListaPaginada(`${def.lista ?? def.base}${qs ? `?${qs}` : ''}`)
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')
  const usaUsuario = def.secoes.some(s => s.campos.some(c => c.t === 'usuario'))
  const usaPerfil = def.secoes.some(s => s.campos.some(c => c.t === 'perfil'))
  const usuarios = useOpcoes(usaUsuario ? '/usuarios' : null)
  const perfis = useOpcoes(usaPerfil ? '/perfis' : null)
  const recarregar = async (id?: number) => {
    carregar()
    if (id && !def.semConsulta) { try { setForm(await api(`${def.base}/${id}`)) } catch (e: any) { setErro(e.message) } }
  }
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro(''); setAviso('')
    try {
      const r = await api(form.id ? `${def.base}/${form.id}` : def.base, { method: form.id ? 'PUT' : 'POST', body: limpar(def, form) })
      if (r?.token) setAviso(`Token gerado (guarde agora, não será exibido de novo): ${r.token}`)
      setForm(r); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const executar = async (a: Acao) => {
    setErro(''); setAviso('')
    if (a.confirmar && !(await confirmarDialogo(a.confirmar))) return
    let body = a.body ? await a.body(form) : {}  // o corpo pode perguntar algo ao usuário (diálogo)
    if (a.motivo) { const m = await pedirTexto(a.motivo); if (!m) return; body = { ...body, [a.campoMotivo ?? 'motivo']: m } }
    try {
      const r = await api(a.caminho(form), { method: 'POST', body })
      if (r?.token) setAviso(`Novo token (guarde agora): ${r.token}`)
      if (r?.conflitos_existentes?.length) setAviso(`${r.conflitos_existentes.length} usuário(s) já acumulam as funções desta regra: veja a aba de análise.`)
      if (r && typeof r === 'object' && r.id === form.id) { setForm({ ...form, ...r }); carregar() } else await recarregar(form.id)
    } catch (e: any) { setErro(e.message) }
  }
  const editavel = !form?.id || !def.editavel || def.editavel(form)
  return <>
    <div className="topo"><h1>{def.titulo}</h1>
      {!def.semNovo && def.novo && <button className="primario" onClick={() => { setErro(''); setAviso(''); setForm(def.novo!()) }}>Novo</button>}</div>
    {def.descricao && <p className="muted">{def.descricao}</p>}
    {def.filtros && <div className="filtros">{def.filtros.map(f => <label key={f.k}>{f.r}<select value={filtro[f.k] ?? ''} onChange={e => setFiltro({ ...filtro, [f.k]: e.target.value })}>
      <option value="">Todos</option>{f.op.map(o => <option key={o} value={o}>{rotulo(o)}</option>)}</select></label>)}</div>}
    {erroLista && !form && <div className="erro">{erroLista}</div>}
    <div className="tabela"><table>
      <thead><tr>{def.colunas.map(([k, r]) => <th key={k}>{r}</th>)}</tr></thead>
      <tbody>{lista.map((x, i) => <tr key={x.id ?? i} className="clicavel" onClick={() => { setErro(''); setAviso(''); setForm({ ...x }); if (x.id) recarregar(x.id) }}>
        {def.colunas.map(([k, , fmt]) => <td key={k}>{fmt ? fmt(x) : ['status', 'estado_conector', 'situacao_sessao', 'resultado'].includes(k) ? <Status s={x[k]} /> : typeof x[k] === 'boolean' ? (x[k] ? 'Sim' : 'Não') : String(x[k] ?? '')}</td>)}</tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum registro.</div>}</div>
    <Paginador total={total} limite={TAMANHO_PAGINA} offset={offset} onMudar={setOffset} />
    {form && <Modal largo titulo={form.id ? `${def.titulo} — ${form.codigo ?? form.numero ?? form.id_incidente ?? form.chave ?? form.nome ?? `#${form.id}`}` : `Novo: ${def.titulo}`} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}{aviso && <div className="aviso">{aviso}</div>}
      {form.status && <p><Status s={form.status} /></p>}
      <form onSubmit={salvar}>
        {def.secoes.map(s => <div key={s.titulo}><h3>{s.titulo}</h3><div className="form">
          {s.campos.filter(c => !c.so || (c.so === 'novo' ? !form.id : !!form.id)).map(c => <CampoForm key={c.k} c={c} valor={form[c.k]} usuarios={usuarios} perfis={perfis}
            desabilitado={!editavel || !!c.ro} set={v => setForm({ ...form, [c.k]: v })} />)}</div></div>)}
        {(def.grades ?? []).map(g => <div className="form" key={g.k}><GradeEditavel titulo={g.titulo} linhas={form[g.k] ?? []} colunas={g.colunas} nova={g.nova}
          ro={g.ro || !editavel} onChange={l => setForm({ ...form, [g.k]: l })} /></div>)}
        {def.extra && form.id && def.extra(form, () => recarregar(form.id), setErro)}
        <div className="botoes">
          {form.id && (def.acoes ?? []).filter(a => !a.quando || a.quando(form)).map(a => <button type="button" key={a.rotulo} className={a.perigo ? 'perigo' : ''} onClick={() => executar(a)}>{a.rotulo}</button>)}
          <button type="button" onClick={() => setForm(null)}>Fechar</button>
          {editavel && <button className="primario">Salvar</button>}
        </div>
      </form>
    </Modal>}
  </>
}

// ---- abas simples --------------------------------------------------------------------------------------

export function Abas({ abas }: { abas: [string, React.ReactNode][] }) {
  const [ativa, setAtiva] = useState(0)
  return <>
    <div className="abas">{abas.map(([n], i) => <button key={n} className={i === ativa ? 'ativa' : ''} onClick={() => setAtiva(i)}>{n}</button>)}</div>
    {abas[ativa][1]}
  </>
}

export function TabelaSimples({ linhas, colunas, vazio = 'Nenhum registro.' }: { linhas: any[]; colunas: [string, string, ((r: any) => any)?][]; vazio?: string }) {
  return <div className="tabela"><table><thead><tr>{colunas.map(([k, r]) => <th key={k}>{r}</th>)}</tr></thead>
    <tbody>{linhas.map((l, i) => <tr key={l.id ?? i}>{colunas.map(([k, , f]) => <td key={k}>{f ? f(l) : typeof l[k] === 'boolean' ? (l[k] ? 'Sim' : 'Não') : String(l[k] ?? '')}</td>)}</tr>)}</tbody>
  </table>{linhas.length === 0 && <div className="vazio">{vazio}</div>}</div>
}

const AMB: Campo = { k: 'ambiente', r: 'Ambiente', t: 'select', op: ['PRODUCAO', 'HOMOLOGACAO', 'DESENVOLVIMENTO'] }
const CTX = (extra: Campo[] = []): { titulo: string; campos: Campo[] } => ({ titulo: '00 · Contexto corporativo', campos: [AMB, ...extra] })
const hoje = () => new Date().toISOString().slice(0, 10)

// ---- Matriz de segregação de funções (ERP-0358) -----------------------------------------------------------

const DEF_SOD: Def = {
  titulo: 'Matriz de segregação de funções', base: '/seguranca/sod/regras',
  descricao: 'Pares de permissões (RECURSO:acao, ex.: FIN_TITULOS:aprovar) que um usuário não pode acumular. Regra ativa bloqueia a concessão de acessos; exceção aprovada por outra pessoa libera até a vigência.',
  colunas: [['codigo', 'Código'], ['par_operacoes', 'Par de operações'], ['gravidade', 'Gravidade'], ['conflitos', 'Pares', r => r.conflitos?.length], ['excecoes_vigentes', 'Exceções vigentes'], ['status', 'Situação']],
  novo: () => ({ codigo: '', par_operacoes: '', risco: '', gravidade: 'ALTA', excecao_permitida: true, aprovacao_compliance: true, ambiente: 'PRODUCAO', conflitos: [] }),
  secoes: [CTX([{ k: 'responsavel_id', r: 'Usuário executor / responsável', t: 'usuario', span: 2 }, { k: 'escopo_governanca', r: 'Escopo de governança', t: 'textarea' }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'codigo', r: 'Código', req: true }, { k: 'par_operacoes', r: 'Par de operações incompatíveis', req: true, span: 3 },
      { k: 'gravidade', r: 'Gravidade', t: 'select', op: ['BAIXA', 'MEDIA', 'ALTA', 'CRITICA'] }, { k: 'excecao_permitida', r: 'Exceção permitida', t: 'check' },
      { k: 'aprovacao_compliance', r: 'Exceção exige aprovação de compliance', t: 'check', span: 2 }, { k: 'risco', r: 'Risco', t: 'textarea', req: true },
      { k: 'controle_compensatorio', r: 'Controle compensatório', t: 'textarea' }]}],
  grades: [{ k: 'conflitos', titulo: '08 · Conflitos', nova: () => ({ papel_a: '', papel_b: '', motivo: '', mitigacao: '' }),
    colunas: [{ k: 'papel_a', r: 'Papel A (RECURSO:acao)' }, { k: 'papel_b', r: 'Papel B (RECURSO:acao)' }, { k: 'motivo', r: 'Motivo' }, { k: 'mitigacao', r: 'Mitigação' }] }],
  acoes: [{ rotulo: 'Ativar', caminho: r => `/seguranca/sod/regras/${r.id}/ativar`, quando: r => r.status !== 'ATIVA', confirmar: 'Ativar a regra? Concessões conflitantes passam a ser bloqueadas.' },
    { rotulo: 'Inativar', caminho: r => `/seguranca/sod/regras/${r.id}/inativar`, quando: r => r.status === 'ATIVA', motivo: 'Motivo da inativação', perigo: true }],
}

const DEF_EXC_SOD: Def = {
  titulo: 'Exceções de segregação', base: '/seguranca/sod/excecoes', semConsulta: true, semNovo: false, editavel: () => false,
  colunas: [['regra', 'Regra'], ['usuario', 'Usuário'], ['vigencia_fim', 'Até', r => dataBR(r.vigencia_fim)], ['solicitante', 'Solicitante'], ['aprovador', 'Aprovador'], ['status', 'Situação']],
  filtros: [{ k: 'status', r: 'Situação', op: ['SOLICITADA', 'APROVADA', 'REPROVADA', 'REVOGADA', 'EXPIRADA'] }],
  novo: () => ({ vigencia_inicio: hoje() }),
  secoes: [{ titulo: 'Exceção', campos: [{ k: 'regra_id', r: 'Regra (id)', t: 'number', req: true }, { k: 'usuario_id', r: 'Usuário', t: 'usuario', req: true, span: 2 },
    { k: 'vigencia_inicio', r: 'Início', t: 'date', req: true }, { k: 'vigencia_fim', r: 'Fim', t: 'date', req: true }, { k: 'motivo', r: 'Justificativa', t: 'textarea', req: true }]}],
  acoes: [{ rotulo: 'Aprovar', caminho: r => `/seguranca/sod/excecoes/${r.id}/decidir`, quando: r => r.status === 'SOLICITADA', body: () => ({ aprovar: true }), motivo: 'Parecer', campoMotivo: 'parecer' },
    { rotulo: 'Reprovar', caminho: r => `/seguranca/sod/excecoes/${r.id}/decidir`, quando: r => r.status === 'SOLICITADA', body: () => ({ aprovar: false }), motivo: 'Motivo da reprovação', campoMotivo: 'parecer', perigo: true },
    { rotulo: 'Revogar', caminho: r => `/seguranca/sod/excecoes/${r.id}/revogar`, quando: r => ['SOLICITADA', 'APROVADA'].includes(r.status), motivo: 'Motivo da revogação', perigo: true }],
}

function AnaliseSod() {
  const { lista, erro } = useLista('/seguranca/sod/analise')
  return <>{erro && <div className="erro">{erro}</div>}
    <TabelaSimples linhas={lista} vazio="Nenhum usuário acumula funções incompatíveis." colunas={[['usuario', 'Usuário'], ['regra', 'Regra'], ['gravidade', 'Gravidade'],
      ['papel_a', 'Papel A'], ['papel_b', 'Papel B'], ['excecao_ate', 'Exceção até', r => r.excecao_ate ? dataBR(r.excecao_ate) : <span className="status CANCELADO">Sem exceção</span>]]} /></>
}

export function SegregacaoFuncoes() {
  return <Abas abas={[['Regras', <TelaCrud def={DEF_SOD} />], ['Exceções', <TelaCrud def={DEF_EXC_SOD} />], ['Análise de conflitos', <><h2>Conflitos atuais</h2><AnaliseSod /></>]]} />
}

// ---- Login e SSO (ERP-0359) -------------------------------------------------------------------------------

const DEF_SSO: Def = {
  titulo: 'Login e SSO (OIDC)', base: '/seguranca/sso/provedores',
  descricao: 'Fluxo authorization code com PKCE (S256), validação do id_token (emissor, audiência, nonce, assinatura) e provisionamento JIT. Use a URL de retorno /sso/callback.',
  colunas: [['codigo', 'Código'], ['nome', 'Provedor'], ['protocolo', 'Protocolo'], ['provisionamento', 'Provisionamento'], ['usuarios_vinculados', 'Usuários vinculados'], ['estado_conector', 'Estado']],
  novo: () => ({ codigo: '', nome: '', protocolo: 'OIDC', algoritmo: 'RS256', escopos: 'openid email profile', tempo_sessao: 480, mfa_politica: 'IDP', provisionamento: 'NENHUM', ambiente: 'PRODUCAO', redirect_uri: `${location.origin}/sso/callback`, mapeamentos: [] }),
  secoes: [CTX([{ k: 'escopo_governanca', r: 'Escopo de governança', t: 'textarea' }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'codigo', r: 'Código', req: true }, { k: 'nome', r: 'Provedor de identidade', req: true, span: 2 },
      { k: 'protocolo', r: 'OIDC/SAML', t: 'select', op: ['OIDC', 'SAML'] }, { k: 'emissor', r: 'Emissor (issuer)', req: true, span: 2 }, { k: 'client_id', r: 'Client ID', req: true, span: 2 },
      { k: 'client_secret', r: 'Client secret (vazio = manter)', t: 'password', span: 2 }, { k: 'algoritmo', r: 'Assinatura', t: 'select', op: ['RS256', 'HS256'] }, { k: 'escopos', r: 'Escopos' },
      { k: 'authorization_endpoint', r: 'Authorization endpoint', req: true, span: 2 }, { k: 'token_endpoint', r: 'Token endpoint', req: true, span: 2 },
      { k: 'jwks_uri', r: 'JWKS URI', span: 2 }, { k: 'userinfo_endpoint', r: 'Userinfo endpoint', span: 2 }, { k: 'redirect_uri', r: 'Redirect URI', req: true, span: 2 },
      { k: 'dominios_permitidos', r: 'Domínios permitidos', span: 2 }, { k: 'tempo_sessao', r: 'Tempo de sessão (min)', t: 'number' },
      { k: 'mfa_politica', r: 'Política de MFA', t: 'select', op: [['IDP', 'MFA no provedor'], ['ERP', 'Exigir MFA do ERP']] },
      { k: 'provisionamento', r: 'Provisionamento', t: 'select', op: [['NENHUM', 'Somente usuários existentes'], ['JIT', 'Criar no primeiro login (JIT)'], ['SCIM', 'Via SCIM']] }]}],
  grades: [{ k: 'mapeamentos', titulo: '08 · Mapeamentos de claims', nova: () => ({ claim: '', campo_usuario: 'email', transformacao: 'NENHUMA' }),
    colunas: [{ k: 'claim', r: 'Claim' }, { k: 'campo_usuario', r: 'Campo do usuário', t: 'select', op: ['email', 'nome', 'id_externo'] }, { k: 'transformacao', r: 'Transformação', t: 'select', op: ['NENHUMA', 'MINUSCULAS', 'MAIUSCULAS'] }] }],
  acoes: [{ rotulo: 'Ativar', caminho: r => `/seguranca/sso/provedores/${r.id}/ativar`, quando: r => r.estado_conector !== 'ATIVO' },
    { rotulo: 'Inativar', caminho: r => `/seguranca/sso/provedores/${r.id}/inativar`, quando: r => r.estado_conector === 'ATIVO', perigo: true, confirmar: 'Inativar o provedor? Os usuários não conseguirão entrar por ele.' }],
}

function Vinculos() {
  const { lista, carregar, erro } = useLista('/seguranca/sso/vinculos')
  const remover = async (id: number) => { if (await confirmarDialogo('Remover o vínculo com a identidade externa?')) { await api(`/seguranca/sso/vinculos/${id}`, { method: 'DELETE' }); carregar() } }
  return <>{erro && <div className="erro">{erro}</div>}
    <p className="muted">Identidades externas ligadas aos usuários: sub do OIDC e externalId do SCIM. O provisionamento SCIM 2.0 fica em /api/scim/v2 com o token de uma credencial técnica do tipo SCIM.</p>
    <TabelaSimples linhas={lista} colunas={[['usuario', 'Usuário'], ['origem', 'Origem'], ['id_externo', 'Identificador externo'], ['criado_em', 'Criado', r => dataHora(r.criado_em)],
      ['ultimo_uso', 'Último uso', r => dataHora(r.ultimo_uso)], ['acao', '', r => <button className="pequeno perigo" onClick={() => remover(r.id)}>Remover</button>]]} /></>
}

export function LoginSso() {
  return <Abas abas={[['Provedores', <TelaCrud def={DEF_SSO} />], ['Vínculos e provisionamento', <><h2>Vínculos</h2><Vinculos /></>]]} />
}

/** Página pública de retorno do provedor de identidade (/sso/callback). */
export function SsoCallback() {
  const navigate = useNavigate()
  const [erro, setErro] = useState('')
  const [mfa, setMfa] = useState('')
  const [pedirMfa, setPedirMfa] = useState(false)
  const params = new URLSearchParams(location.search)
  const concluir = useCallback(async (codigo_mfa?: string) => {
    try {
      const r = await api('/auth/sso/callback', { body: { state: params.get('state'), code: params.get('code'), codigo_mfa } })
      setToken(r.access_token); navigate('/')
    } catch (e: any) { setErro(e.message); if (String(e.message).includes('MFA')) setPedirMfa(true) }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (params.get('error')) setErro(`Provedor recusou: ${params.get('error_description') ?? params.get('error')}`); else concluir() }, [concluir]) // eslint-disable-line react-hooks/exhaustive-deps
  return <div className="login"><div className="card"><h1>Entrando pelo SSO…</h1>{erro && <div className="erro">{erro}</div>}
    {pedirMfa && <form onSubmit={e => { e.preventDefault(); concluir(mfa) }}><input placeholder="Código MFA" value={mfa} onChange={e => setMfa(e.target.value)} /><button className="primario">Confirmar</button></form>}
    {erro && !pedirMfa && <a href="/login">Voltar ao login</a>}</div></div>
}

/** Botões de SSO para a tela de login (só aparecem com provedor ativo). */
export function BotoesSso() {
  const [provedores, setProvedores] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => { api('/auth/sso/provedores').then(setProvedores).catch(() => setProvedores([])) }, [])
  const entrar = async (codigo: string) => {
    try { const r = await api(`/auth/sso/${codigo}/iniciar`, { method: 'POST' }); location.href = r.authorization_url } catch (e: any) { setErro(e.message) }
  }
  if (!provedores.length) return null
  return <div className="botoes" style={{ flexDirection: 'column' }}>{erro && <div className="erro">{erro}</div>}
    {provedores.map(p => <button type="button" key={p.codigo} onClick={() => entrar(p.codigo)}>Entrar com {p.nome}</button>)}</div>
}

// ---- Dispositivos e sessões (ERP-0360) ----------------------------------------------------------------------

function SessoesAtivas() {
  const { lista, carregar, erro } = useLista('/seguranca/sessoes')
  const encerrar = async (id: number) => { const m = await pedirTexto('Motivo da revogação'); if (!m) return; await api(`/seguranca/sessoes/${id}/revogar`, { body: { motivo: m } }); carregar() }
  return <>{erro && <div className="erro">{erro}</div>}<button onClick={carregar}>Atualizar</button>
    <TabelaSimples linhas={lista} vazio="Ninguém conectado." colunas={[['usuario', 'Usuário'], ['dispositivo', 'Dispositivo'], ['local_aproximado', 'Local aproximado'], ['metodo', 'Método'],
      ['inicio', 'Login', r => dataHora(r.inicio)], ['ultimo_uso', 'Última atividade', r => dataHora(r.ultimo_uso)], ['token_id_hash', 'Token (hash)'],
      ['acao', '', r => <button className="pequeno perigo" onClick={() => encerrar(r.id)}>Revogar</button>]]} /></>
}

function HistoricoSessoes() {
  const { lista, erro } = useLista('/seguranca/sessoes/historico')
  const [eventos, setEventos] = useState<any[] | null>(null)
  return <>{erro && <div className="erro">{erro}</div>}
    <TabelaSimples linhas={lista} colunas={[['usuario', 'Usuário'], ['dispositivo', 'Dispositivo'], ['local_aproximado', 'Local'], ['login_data', 'Login', r => dataHora(r.login_data)],
      ['ultima_atividade', 'Última atividade', r => dataHora(r.ultima_atividade)], ['situacao_sessao', 'Situação', r => <Status s={r.situacao_sessao} />], ['revogacao', 'Revogação'],
      ['ev', '', r => <button className="pequeno" onClick={async () => setEventos(await api(`/seguranca/sessoes/${r.id}/eventos`))}>Eventos</button>]]} />
    {eventos && <Modal titulo="Eventos da sessão" onFechar={() => setEventos(null)}><TabelaSimples linhas={eventos} colunas={[['tipo', 'Tipo'], ['data', 'Data', r => dataHora(r.data)], ['ip_truncado', 'IP (truncado)'], ['resultado', 'Resultado']]} /></Modal>}</>
}

function Dispositivos() {
  const { lista, carregar, erro } = useLista('/seguranca/dispositivos')
  const [msg, setMsg] = useState('')
  const acao = async (id: number, nome: string, motivo?: boolean) => {
    setMsg('')
    let body = {}
    if (motivo) { const m = await pedirTexto('Motivo do bloqueio'); if (!m) return; body = { motivo: m } }
    try { await api(`/seguranca/dispositivos/${id}/${nome}`, { body }); carregar() } catch (e: any) { setMsg(e.message) }
  }
  return <>{(erro || msg) && <div className="erro">{erro || msg}</div>}
    <TabelaSimples linhas={lista} colunas={[['usuario', 'Usuário'], ['descricao', 'Dispositivo'], ['ultimo_ip', 'Último IP (truncado)'], ['primeiro_acesso', 'Primeiro acesso', r => dataHora(r.primeiro_acesso)],
      ['ultimo_acesso', 'Último acesso', r => dataHora(r.ultimo_acesso)], ['sessoes_ativas', 'Sessões ativas'], ['confiavel', 'Confiável'], ['bloqueado', 'Bloqueado'],
      ['acoes', '', r => <>{!r.bloqueado && <button className="pequeno" onClick={() => acao(r.id, 'confiar')}>Confiar</button>}
        {r.bloqueado ? <button className="pequeno" onClick={() => acao(r.id, 'desbloquear')}>Desbloquear</button> : <button className="pequeno perigo" onClick={() => acao(r.id, 'bloquear', true)}>Bloquear</button>}</>]]} /></>
}

export function DispositivosSessoes() {
  return <><div className="topo"><h1>Dispositivos e sessões</h1></div>
    <Abas abas={[['Sessões ativas', <SessoesAtivas />], ['Histórico de sessões', <HistoricoSessoes />], ['Dispositivos', <Dispositivos />]]} /></>
}

// ---- Rotação de credenciais técnicas (ERP-0361) ---------------------------------------------------------------

const DEF_CRED: Def = {
  titulo: 'Credenciais técnicas', base: '/seguranca/credenciais',
  descricao: 'Tokens SCIM (o ERP guarda só o hash), client secret dos provedores OIDC e referências a segredos em cofre (vault://, env:). Chaves de API das integrações ficam em Integrações > Sistemas e credenciais.',
  colunas: [['id_credencial', 'Credencial'], ['tipo', 'Tipo'], ['aplicativo', 'Aplicativo'], ['proxima_rotacao', 'Próxima rotação', r => <span className={r.rotacao_vencida ? 'status CANCELADO' : ''}>{dataBR(r.proxima_rotacao)}</span>],
    ['ultimo_uso', 'Último uso', r => dataHora(r.ultimo_uso)], ['responsavel', 'Responsável'], ['status', 'Situação']],
  novo: () => ({ tipo: 'SCIM', aplicativo: '', vigencia_inicio: hoje(), periodicidade_dias: 90, ambiente: 'PRODUCAO', escopos: '' }),
  editavel: r => r.status === 'ATIVA',
  secoes: [CTX(), { titulo: '01 · Identificação e operação', campos: [{ k: 'tipo', r: 'Tipo', t: 'select', op: ['SCIM', 'OIDC', 'EXTERNA'], req: true }, { k: 'aplicativo', r: 'Aplicativo', req: true, span: 2 },
    { k: 'id_credencial', r: 'ID da credencial', ro: true, so: 'edicao' }, { k: 'cofre_segredo', r: 'Cofre do segredo (vault://…)', span: 2 }, { k: 'provedor_id', r: 'Provedor OIDC (id)', t: 'number' },
    { k: 'perfil_padrao_id', r: 'Perfil padrão (SCIM)', t: 'perfil' }, { k: 'escopos', r: 'Escopos', span: 2 }, { k: 'vigencia_inicio', r: 'Vigência de', t: 'date', req: true },
    { k: 'vigencia_fim', r: 'até', t: 'date' }, { k: 'periodicidade_dias', r: 'Rotação a cada (dias)', t: 'number' }, { k: 'proxima_rotacao', r: 'Próxima rotação', t: 'date', ro: true, so: 'edicao' },
    { k: 'responsavel_id', r: 'Responsável', t: 'usuario', req: true, span: 2 }]}],
  grades: [{ k: 'rotacoes', titulo: '08 · Rotações', ro: true, nova: () => ({}), colunas: [{ k: 'data', r: 'Data' }, { k: 'operador', r: 'Operador' }, { k: 'resultado', r: 'Resultado' }, { k: 'revogada', r: 'Anterior revogada', t: 'check' }] }],
  preparar: f => { const { rotacoes, ...resto } = f; return resto },
  acoes: [{ rotulo: 'Rotacionar', caminho: r => `/seguranca/credenciais/${r.id}/rotacionar`, quando: r => r.status === 'ATIVA',
    body: async r => r.tipo === 'EXTERNA' ? { nova_referencia: await pedirTexto('Nova referência no cofre') } : r.tipo === 'OIDC' ? { novo_segredo: await pedirTexto('Novo client secret') } : {} },
    { rotulo: 'Revogar', caminho: r => `/seguranca/credenciais/${r.id}/revogar`, quando: r => r.status === 'ATIVA', motivo: 'Motivo da revogação', perigo: true }],
}

function ChavesApi() {
  const { lista, erro } = useLista('/seguranca/credenciais/chaves-api')
  return <>{erro && <div className="erro">{erro}</div>}<p className="muted">Somente leitura — gestão em <a href="/integracoes/sistemas">Integrações</a>.</p>
    <TabelaSimples linhas={lista} colunas={[['aplicativo', 'Sistema'], ['id_credencial', 'Prefixo'], ['escopos', 'Escopos'], ['vigencia_fim', 'Vigência até', r => dataBR(r.vigencia_fim)],
      ['ultimo_uso', 'Último uso', r => dataHora(r.ultimo_uso)], ['ativa', 'Ativa']]} /></>
}

export function CredenciaisTecnicas() {
  return <Abas abas={[['Credenciais técnicas', <TelaCrud def={DEF_CRED} />], ['Chaves de API (integrações)', <ChavesApi />]]} />
}

// ---- Aprovação de acessos (ERP-0362) ------------------------------------------------------------------------

const DEF_SOL: Def = {
  titulo: 'Aprovação de acessos', base: '/seguranca/solicitacoes',
  descricao: 'Solicitação com aprovação do gestor e da segurança (pessoas diferentes do beneficiário). Prazo preenchido = acesso temporário que expira sozinho.',
  colunas: [['numero', 'Nº'], ['beneficiario', 'Beneficiário'], ['perfil', 'Perfil'], ['sistema_nome', 'Sistema'], ['prazo_acesso', 'Prazo', r => r.prazo_acesso ? dataBR(r.prazo_acesso) : 'Permanente'],
    ['conflito_sod', 'Conflito SoD'], ['status', 'Situação']],
  filtros: [{ k: 'status', r: 'Situação', op: ['RASCUNHO', 'APROVACAO_GESTOR', 'APROVACAO_SEG', 'CONCEDIDA', 'REPROVADA', 'CANCELADA'] }],
  novo: () => ({ ambiente: 'PRODUCAO', justificativa: '' }), editavel: r => r.status === 'RASCUNHO',
  secoes: [CTX([{ k: 'solicitante', r: 'Usuário solicitante', ro: true, so: 'edicao', span: 2 }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'beneficiario_id', r: 'Usuário beneficiário', t: 'usuario', req: true, span: 2 }, { k: 'perfil_id', r: 'Perfil solicitado', t: 'perfil', req: true, span: 2 },
      { k: 'prazo_acesso', r: 'Prazo do acesso', t: 'date' }, { k: 'justificativa', r: 'Justificativa', t: 'textarea', req: true }]},
    { titulo: '07 · Processo e aprovação', campos: [{ k: 'gestor_aprovador_id', r: 'Gestor aprovador', t: 'usuario', req: true, span: 2 }, { k: 'seguranca_aprovador_id', r: 'Aprovador da segurança', t: 'usuario', req: true, span: 2 }]}],
  grades: [{ k: 'etapas', titulo: '08 · Etapas', ro: true, nova: () => ({}), colunas: [{ k: 'etapa', r: 'Etapa' }, { k: 'aprovador', r: 'Aprovador' }, { k: 'decisao', r: 'Decisão' }, { k: 'data', r: 'Data' }, { k: 'justificativa', r: 'Justificativa' }] }],
  acoes: [{ rotulo: 'Enviar para aprovação', caminho: r => `/seguranca/solicitacoes/${r.id}/enviar`, quando: r => r.status === 'RASCUNHO' },
    { rotulo: 'Aprovar etapa', caminho: r => `/seguranca/solicitacoes/${r.id}/decidir`, quando: r => r.status.startsWith('APROVACAO'), body: () => ({ aprovar: true }) },
    { rotulo: 'Reprovar', caminho: r => `/seguranca/solicitacoes/${r.id}/decidir`, quando: r => r.status.startsWith('APROVACAO'), body: () => ({ aprovar: false }), motivo: 'Justificativa da reprovação', campoMotivo: 'justificativa', perigo: true },
    { rotulo: 'Cancelar', caminho: r => `/seguranca/solicitacoes/${r.id}/cancelar`, quando: r => ['RASCUNHO', 'APROVACAO_GESTOR', 'APROVACAO_SEG'].includes(r.status), motivo: 'Motivo do cancelamento', perigo: true }],
}
export const AprovacaoAcessos = () => <TelaCrud def={DEF_SOL} />

// ---- Acessos temporários e histórico de concessões -----------------------------------------------------------

const DEF_TEMP: Def = {
  titulo: 'Acessos temporários', base: '/seguranca/acessos-temporarios', semConsulta: true, editavel: r => !r.id,
  descricao: 'O perfil soma às permissões do usuário até o fim informado (máx. 90 dias) e a rotina seguranca_expirar_acessos o encerra, gravando o histórico.',
  colunas: [['usuario', 'Usuário'], ['perfil', 'Perfil'], ['inicio', 'Início', r => dataHora(r.inicio)], ['fim', 'Fim', r => dataHora(r.fim)], ['origem', 'Origem'], ['concedido_por_nome', 'Concedido por'], ['status', 'Situação']],
  filtros: [{ k: 'status', r: 'Situação', op: ['ATIVO', 'EXPIRADO', 'REVOGADO'] }],
  novo: () => ({ motivo: '' }),
  secoes: [{ titulo: 'Concessão temporária', campos: [{ k: 'usuario_id', r: 'Usuário', t: 'usuario', req: true, span: 2 }, { k: 'perfil_id', r: 'Perfil', t: 'perfil', req: true, span: 2 },
    { k: 'fim', r: 'Válido até', t: 'datetime', req: true }, { k: 'motivo', r: 'Justificativa', t: 'textarea', req: true }]}],
  acoes: [{ rotulo: 'Revogar agora', caminho: r => `/seguranca/acessos-temporarios/${r.id}/revogar`, quando: r => r.status === 'ATIVO', motivo: 'Motivo da revogação', perigo: true }],
}

function HistoricoConcessoes() {
  const [origem, setOrigem] = useState('')
  const { lista, erro } = useLista(`/seguranca/historico-concessoes${origem ? `?origem=${origem}` : ''}`)
  return <>{erro && <div className="erro">{erro}</div>}
    <div className="filtros"><label>Origem<select value={origem} onChange={e => setOrigem(e.target.value)}><option value="">Todas</option>
      {['MANUAL', 'SOLICITACAO', 'TEMPORARIO', 'SCIM', 'REVISAO', 'DESLIGAMENTO', 'SSO'].map(o => <option key={o}>{o}</option>)}</select></label>
      <button onClick={() => baixar(`/seguranca/historico-concessoes?formato=csv${origem ? `&origem=${origem}` : ''}`, { nome: 'historico_concessoes.csv' })}>Exportar CSV</button></div>
    <TabelaSimples linhas={lista} colunas={[['data_hora', 'Data', r => dataHora(r.data_hora)], ['usuario', 'Usuário'], ['operacao', 'Operação', r => <Status s={r.operacao === 'CONCEDIDO' ? 'ATIVO' : r.operacao === 'ALTERADO' ? 'ABERTO' : 'REVOGADO'} />],
      ['operacao2', 'Tipo', r => r.operacao], ['origem', 'Origem'], ['sistema', 'Sistema'], ['perfil', 'Perfil'], ['referencia', 'Referência'], ['temporario_ate', 'Temporário até', r => dataHora(r.temporario_ate)],
      ['autor', 'Autor'], ['motivo', 'Motivo']]} /></>
}

export function AcessosConcessoes() {
  return <Abas abas={[['Acessos temporários', <TelaCrud def={DEF_TEMP} />], ['Histórico de concessões', <><h2>Histórico de concessões</h2><HistoricoConcessoes /></>]]} />
}

// ---- Revisão periódica de acesso (ERP-0363) ------------------------------------------------------------------

function ItensRevisao({ c, recarregar, setErro }: { c: any; recarregar: () => void; setErro: (m: string) => void }) {
  const decidir = async (item: any, decisao: string) => {
    const motivo = decisao === 'REVOGAR' || item.alerta ? await pedirTexto('Motivo da decisão') : ''
    if (motivo === null) return
    try { await api(`/seguranca/revisoes/${c.id}/itens/${item.id}/decidir`, { body: { decisao, motivo } }); recarregar() } catch (e: any) { setErro(e.message) }
  }
  if (!c.itens?.length) return null
  return <><h3>08 · Revisões</h3><p className="muted">{c.usuarios_revisados}/{c.usuarios_total} usuário(s) revisado(s) · {c.excessos_detectados} excesso(s) · {c.revogacoes_pendentes} revogação(ões) pendente(s)</p>
    <TabelaSimples linhas={c.itens} colunas={[['usuario', 'Usuário'], ['sistema', 'Sistema'], ['perfil', 'Perfil'], ['ultimo_acesso', 'Último acesso', r => dataHora(r.ultimo_acesso)],
      ['alerta', 'Alerta', r => r.alerta ? <span className="status CANCELADO">{r.alerta}</span> : ''], ['decisao', 'Decisão'], ['motivo', 'Motivo'],
      ['acoes', '', r => c.status === 'EM_ANDAMENTO' && <><button type="button" className="pequeno" onClick={() => decidir(r, 'MANTER')}>Manter</button><button type="button" className="pequeno perigo" onClick={() => decidir(r, 'REVOGAR')}>Revogar</button></>]]} /></>
}

const DEF_REV: Def = {
  titulo: 'Revisão periódica de acesso', base: '/seguranca/revisoes',
  colunas: [['numero', 'Nº'], ['campanha', 'Campanha'], ['escopo', 'Escopo'], ['gestor_revisor', 'Revisor'], ['prazo', 'Prazo', r => dataBR(r.prazo)], ['excessos_detectados', 'Excessos'], ['status', 'Situação']],
  novo: () => ({ campanha: '', escopo: 'TODOS', ambiente: 'PRODUCAO' }), editavel: r => r.status === 'RASCUNHO',
  secoes: [CTX([{ k: 'escopo_governanca', r: 'Escopo de governança', t: 'textarea' }]),
    { titulo: '01 · Identificação e operação', campos: [{ k: 'campanha', r: 'Campanha', req: true, span: 2 },
      { k: 'escopo', r: 'Escopo', t: 'select', op: ['TODOS', 'GLOBAIS', 'CADASTROS', 'COMERCIAL', 'COMPRAS', 'ESTOQUE', 'FISCAL', 'FINANCEIRO', 'CONTABIL', 'PATRIMONIO', 'RH'] },
      { k: 'prazo', r: 'Prazo', t: 'date', req: true }, { k: 'gestor_revisor_id', r: 'Gestor revisor', t: 'usuario', req: true, span: 2 },
      { k: 'data_conclusao', r: 'Data de conclusão', ro: true, so: 'edicao' }]}],
  extra: (c, recarregar, setErro) => <ItensRevisao c={c} recarregar={recarregar} setErro={setErro} />,
  acoes: [{ rotulo: 'Iniciar campanha', caminho: r => `/seguranca/revisoes/${r.id}/iniciar`, quando: r => r.status === 'RASCUNHO', confirmar: 'Fotografar os acessos atuais e iniciar a revisão?' },
    { rotulo: 'Concluir e aplicar revogações', caminho: r => `/seguranca/revisoes/${r.id}/concluir`, quando: r => r.status === 'EM_ANDAMENTO', confirmar: 'Concluir? Os acessos marcados para revogar serão retirados.' },
    { rotulo: 'Cancelar', caminho: r => `/seguranca/revisoes/${r.id}/cancelar`, quando: r => ['RASCUNHO', 'EM_ANDAMENTO'].includes(r.status), motivo: 'Motivo do cancelamento', perigo: true }],
}
export const RevisaoAcessos = () => <TelaCrud def={DEF_REV} />

// ---- Política de senha/MFA (ERP-0364) e MFA do usuário --------------------------------------------------------

export function PoliticaAcesso() {
  const [p, setP] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const exc = useLista('/seguranca/politica-acesso/excecoes')
  const [nova, setNova] = useState<any>({ usuario_id: '', motivo: '', vigencia: hoje() })
  useEffect(() => { api('/seguranca/politica-acesso').then(setP).catch(e => setErro(e.message)) }, [])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro(''); setMsg('')
    try { await api('/seguranca/politica-acesso', { method: 'PUT', body: { ...p, dispositivo_confiavel_dias: Number(p.dispositivo_confiavel_dias) } }); setMsg('Política de acesso salva.') } catch (e: any) { setErro(e.message) }
  }
  const incluir = async () => {
    setErro('')
    try { await api('/seguranca/politica-acesso/excecoes', { body: { ...nova, usuario_id: Number(nova.usuario_id) } }); setNova({ usuario_id: '', motivo: '', vigencia: hoje() }); exc.carregar() } catch (e: any) { setErro(e.message) }
  }
  if (!p) return erro ? <div className="erro">{erro}</div> : null
  return <>
    <h2>Método de login e MFA</h2>
    {erro && <div className="erro">{erro}</div>}{msg && <div className="ok">{msg}</div>}
    <p className="muted">{p.usuarios_com_mfa} de {p.usuarios_ativos} usuário(s) ativo(s) com MFA (TOTP, RFC 6238).</p>
    <form className="card form" style={{ maxWidth: 680 }} onSubmit={salvar}>
      <label className="span2">Método senha/SSO<select value={p.metodo} onChange={e => setP({ ...p, metodo: e.target.value })}>
        <option value="SENHA">Somente senha</option><option value="SENHA_E_SSO">Senha e SSO</option><option value="SSO">Somente SSO (admin mantém senha)</option></select></label>
      <label className="span2">Recuperação de conta<select value={p.recuperacao_conta} onChange={e => setP({ ...p, recuperacao_conta: e.target.value })}>
        <option value="CODIGOS">Códigos de recuperação</option><option value="ADMINISTRADOR">Redefinição pelo administrador</option></select></label>
      <label className="span2 check"><input type="checkbox" checked={p.mfa_obrigatorio} onChange={e => setP({ ...p, mfa_obrigatorio: e.target.checked })} />MFA obrigatório para todos</label>
      <label className="span2 check"><input type="checkbox" checked={p.mfa_admin_obrigatorio} onChange={e => setP({ ...p, mfa_admin_obrigatorio: e.target.checked })} />MFA obrigatório para administradores</label>
      <label className="span2">Tipos de MFA<input disabled value={p.mfa_tipos} /></label>
      <label className="span2">Dispositivo confiável (dias, 0 = não)<input type="number" value={p.dispositivo_confiavel_dias} onChange={e => setP({ ...p, dispositivo_confiavel_dias: e.target.value })} /></label>
      <div className="span4 botoes"><button className="primario">Salvar</button></div>
    </form>
    <h3>08 · Exceções (dispensa temporária de MFA, até 30 dias)</h3>
    <TabelaSimples linhas={exc.lista} colunas={[['usuario', 'Usuário'], ['motivo', 'Motivo'], ['vigencia', 'Vigência', r => dataBR(r.vigencia)], ['vigente', 'Vigente'],
      ['x', '', r => <button className="pequeno perigo" onClick={async () => { await api(`/seguranca/politica-acesso/excecoes/${r.id}`, { method: 'DELETE' }); exc.carregar() }}>Remover</button>]]} />
    <div className="filtros"><label>Usuário (id)<input type="number" value={nova.usuario_id} onChange={e => setNova({ ...nova, usuario_id: e.target.value })} /></label>
      <label>Motivo<input value={nova.motivo} onChange={e => setNova({ ...nova, motivo: e.target.value })} /></label>
      <label>Até<input type="date" value={nova.vigencia} onChange={e => setNova({ ...nova, vigencia: e.target.value })} /></label><button onClick={incluir}>Incluir exceção</button></div>
  </>
}

/** Cadastro do autenticador do próprio usuário. Também usado na tela de login quando a política exige MFA. */
export function MeuMfa({ aoConcluir }: { aoConcluir?: (token?: string) => void }) {
  const [st, setSt] = useState<any>(null)
  const [ini, setIni] = useState<any>(null)
  const [codigo, setCodigo] = useState('')
  const [codigos, setCodigos] = useState<string[]>([])
  const [erro, setErro] = useState('')
  const carregar = () => api('/auth/mfa').then(setSt).catch(e => setErro(e.message))
  useEffect(() => { carregar() }, [])
  const iniciar = async () => { setErro(''); try { setIni(await api('/auth/mfa/iniciar', { method: 'POST' })) } catch (e: any) { setErro(e.message) } }
  const confirmar = async () => {
    setErro('')
    try { const r = await api('/auth/mfa/confirmar', { body: { codigo } }); setCodigos(r.codigos_recuperacao); setIni(null); carregar(); if (r.access_token) setToken(r.access_token) } catch (e: any) { setErro(e.message) }
  }
  const desativar = async () => { const c = await pedirTexto('Código atual do autenticador'); if (!c) return; try { await api('/auth/mfa/desativar', { body: { codigo: c } }); carregar() } catch (e: any) { setErro(e.message) } }
  return <div className="card" style={{ maxWidth: 560 }}>
    <h2>Autenticação em dois fatores</h2>{erro && <div className="erro">{erro}</div>}
    {st && <p>Situação: <Status s={st.ativo ? 'ATIVO' : 'INATIVO'} /> {st.exigido && <span className="aviso">A política exige MFA para você.</span>}{st.ativo && <span className="muted"> · {st.codigos_restantes} código(s) de recuperação</span>}</p>}
    {st && !st.ativo && !ini && <button className="primario" onClick={iniciar}>Cadastrar autenticador</button>}
    {ini && <><p className="muted">{ini.instrucoes}. Chave para digitar no aplicativo:</p><pre style={{ userSelect: 'all' }}>{ini.segredo}</pre>
      <p className="muted" style={{ wordBreak: 'break-all' }}>{ini.uri}</p>
      <div className="filtros"><label>Código de 6 dígitos<input inputMode="numeric" value={codigo} onChange={e => setCodigo(e.target.value)} /></label><button className="primario" onClick={confirmar}>Confirmar</button></div></>}
    {codigos.length > 0 && <div className="aviso">Guarde os códigos de recuperação (uso único): <pre>{codigos.join('  ')}</pre>
      {aoConcluir && <button className="primario" onClick={() => aoConcluir()}>Continuar</button>}</div>}
    {st?.ativo && !st.exigido && <button className="perigo" onClick={desativar}>Desativar MFA</button>}
  </div>
}

export const MfaUsuario = () => <><div className="topo"><h1>Meu MFA</h1></div><MeuMfa /></>

// ---- Logs imutáveis (ERP-0366) -----------------------------------------------------------------------------

export function LogsImutaveis() {
  const [filtro, setFiltro] = useState({ entidade: '', registro_id: '' })
  const qs = Object.entries(filtro).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&')
  const { lista, carregar, erro } = useLista(`/seguranca/logs-imutaveis${qs ? `?${qs}` : ''}`)
  const [verif, setVerif] = useState<any>(null)
  const [det, setDet] = useState<any>(null)
  const [novo, setNovo] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const selar = async () => { setMsg(''); try { const r = await api('/seguranca/logs-imutaveis/selar', { method: 'POST' }); setMsg(`${r.eventos_selados} evento(s) selado(s) de ${r.alteracoes_lidas} alteração(ões).`); carregar() } catch (e: any) { setMsg(e.message) } }
  const verificar = async () => setVerif(await api('/seguranca/logs-imutaveis/verificacao'))
  const registrar = async (e: React.FormEvent) => {
    e.preventDefault(); setMsg('')
    try {
      const corpo = { ...novo, valor_antes: novo.valor_antes ? JSON.parse(novo.valor_antes) : null, valor_depois: novo.valor_depois ? JSON.parse(novo.valor_depois) : null }
      await api('/seguranca/logs-imutaveis', { body: corpo }); setNovo(null); carregar()
    } catch (e: any) { setMsg(e.message) }
  }
  return <>
    <div className="topo"><h1>Logs imutáveis operacionais</h1><div className="botoes" style={{ marginTop: 0 }}>
      <button onClick={selar}>Selar alterações pendentes</button><button onClick={verificar}>Verificar cadeia</button>
      <button className="primario" onClick={() => setNovo({ entidade: '', tipo_evento: 'AJUSTE', justificativa: '' })}>Registrar evento</button></div></div>
    <p className="muted">Livro encadeado por SHA-256 (cada evento carrega o hash do anterior). O banco recusa UPDATE e DELETE; a verificação recalcula a cadeia e confere a trilha de origem.</p>
    {(erro || msg) && <div className={erro ? 'erro' : 'aviso'}>{erro || msg}</div>}
    {verif && <div className={verif.integro ? 'ok' : 'erro'}>{verif.integro ? `Cadeia íntegra: ${verif.eventos} evento(s), último hash ${String(verif.ultimo_hash).slice(0, 16)}…` : `Divergências: ${verif.divergencias.map((d: any) => `#${d.sequencia} ${d.problema}`).join('; ')}`}</div>}
    <div className="filtros"><label>Entidade<input value={filtro.entidade} onChange={e => setFiltro({ ...filtro, entidade: e.target.value })} /></label>
      <label>Registro<input value={filtro.registro_id} onChange={e => setFiltro({ ...filtro, registro_id: e.target.value })} /></label></div>
    <div className="tabela"><table><thead><tr><th>Seq.</th><th>Timestamp UTC</th><th>Entidade</th><th>Registro</th><th>Tipo</th><th>Usuário</th><th>Justificativa</th><th>Hash</th></tr></thead>
      <tbody>{lista.map(e => <tr key={e.id} className="clicavel" onClick={() => setDet(e)}><td>{e.sequencia}</td><td>{dataHora(e.timestamp_utc)}</td><td>{e.entidade}</td><td>{e.registro_id}</td>
        <td>{e.tipo_evento}</td><td>{e.usuario}</td><td>{e.justificativa}</td><td><code>{String(e.hash_evento).slice(0, 12)}</code></td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhum evento selado.</div>}</div>
    {det && <Modal largo titulo={`Evento ${det.sequencia}`} onFechar={() => setDet(null)}>
      <div className="form"><label className="span2">Entidade<input disabled value={det.entidade} /></label><label className="span1">Tipo<input disabled value={det.tipo_evento} /></label>
        <label className="span1">Documento<input disabled value={det.documento_id ?? ''} /></label><label className="span4">Hash do evento<input disabled value={det.hash_evento} /></label>
        <label className="span4">Hash anterior<input disabled value={det.hash_anterior} /></label><label className="span2">Valor antes<textarea disabled value={det.valor_antes ?? ''} /></label>
        <label className="span2">Valor depois<textarea disabled value={det.valor_depois ?? ''} /></label></div>
      <h3>08 · Campos alterados</h3><TabelaSimples linhas={det.campos_alterados} colunas={[['campo', 'Campo'], ['anterior', 'Anterior'], ['novo', 'Novo'], ['sensivel', 'Sensível']]} />
      <div className="botoes"><button onClick={() => setDet(null)}>Fechar</button></div></Modal>}
    {novo && <Modal titulo="Registrar evento operacional" onFechar={() => setNovo(null)}>
      {msg && <div className="erro">{msg}</div>}
      <form onSubmit={registrar} className="form">
        <label className="span2">Entidade<input required value={novo.entidade} onChange={e => setNovo({ ...novo, entidade: e.target.value })} /></label>
        <label className="span1">Tipo de evento<input required value={novo.tipo_evento} onChange={e => setNovo({ ...novo, tipo_evento: e.target.value })} /></label>
        <label className="span1">Registro<input value={novo.registro_id ?? ''} onChange={e => setNovo({ ...novo, registro_id: e.target.value })} /></label>
        <label className="span2">Valor antes (JSON)<textarea value={novo.valor_antes ?? ''} onChange={e => setNovo({ ...novo, valor_antes: e.target.value })} /></label>
        <label className="span2">Valor depois (JSON)<textarea value={novo.valor_depois ?? ''} onChange={e => setNovo({ ...novo, valor_depois: e.target.value })} /></label>
        <label className="span2">Documento (id)<input value={novo.documento_id ?? ''} onChange={e => setNovo({ ...novo, documento_id: e.target.value })} /></label>
        <label className="span4">Justificativa<textarea required value={novo.justificativa} onChange={e => setNovo({ ...novo, justificativa: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setNovo(null)}>Cancelar</button><button className="primario">Registrar</button></div></form></Modal>}
  </>
}

// ---- Incidentes de segurança (ERP-0367) ---------------------------------------------------------------------

const transicao = (acao: string, extra: Partial<Acao> = {}): Acao => ({ rotulo: rotulo(acao), caminho: r => `/seguranca/incidentes/${r.id}/transicao`, body: () => ({ acao }), ...extra })
const DEF_INC: Def = {
  titulo: 'Gestão de incidentes de segurança', base: '/seguranca/incidentes',
  colunas: [['id_incidente', 'ID'], ['titulo', 'Título'], ['severidade', 'Severidade', r => <Status s={r.severidade === 'CRITICA' ? 'CRITICA' : r.severidade} />], ['origem_deteccao', 'Origem'],
    ['data_descoberta', 'Descoberta', r => dataHora(r.data_descoberta)], ['responsavel_investigacao', 'Responsável'], ['status', 'Situação']],
  filtros: [{ k: 'status', r: 'Situação', op: ['ABERTO', 'EM_INVESTIGACAO', 'CONTIDO', 'ERRADICADO', 'ENCERRADO', 'CANCELADO'] }, { k: 'severidade', r: 'Severidade', op: ['BAIXA', 'MEDIA', 'ALTA', 'CRITICA'] }],
  novo: () => ({ titulo: '', origem_deteccao: 'MONITORAMENTO', severidade: 'MEDIA', data_descoberta: new Date().toISOString().slice(0, 16), ambiente: 'PRODUCAO', acoes: [] }),
  editavel: r => !['ENCERRADO', 'CANCELADO'].includes(r.status),
  secoes: [CTX(), { titulo: '01 · Identificação e operação', campos: [{ k: 'id_incidente', r: 'ID do incidente', ro: true, so: 'edicao' }, { k: 'titulo', r: 'Título', req: true, span: 3 },
    { k: 'origem_deteccao', r: 'Origem da detecção', t: 'select', op: ['MONITORAMENTO', 'USUARIO', 'AUDITORIA', 'TERCEIRO', 'AUTOMATICO'] }, { k: 'severidade', r: 'Severidade', t: 'select', op: ['BAIXA', 'MEDIA', 'ALTA', 'CRITICA'] },
    { k: 'data_descoberta', r: 'Data da descoberta', t: 'datetime', req: true }, { k: 'envolve_dados_pessoais', r: 'Envolve dados pessoais (LGPD)', t: 'check' },
    { k: 'responsavel_investigacao_id', r: 'Responsável pela investigação', t: 'usuario', req: true, span: 2 }, { k: 'ativos_afetados', r: 'Ativos afetados', t: 'textarea', req: true },
    { k: 'medidas_contencao', r: 'Medidas de contenção', t: 'textarea' }, { k: 'causa_raiz', r: 'Causa raiz', t: 'textarea' }, { k: 'licoes_aprendidas', r: 'Lições aprendidas', t: 'textarea' }]}],
  grades: [{ k: 'acoes', titulo: '08 · Ações', nova: () => ({ descricao: '', prazo: null, evidencia: '', concluida: false }),
    colunas: [{ k: 'descricao', r: 'Descrição' }, { k: 'responsavel_id', r: 'Responsável (id)', t: 'number' }, { k: 'prazo', r: 'Prazo', t: 'date' }, { k: 'evidencia', r: 'Evidência' }, { k: 'concluida', r: 'Concluída', t: 'check' }] }],
  preparar: f => ({ ...f, acoes: (f.acoes ?? []).map((a: any) => ({ descricao: a.descricao, responsavel_id: a.responsavel_id || null, prazo: a.prazo || null, evidencia: a.evidencia || null, concluida: !!a.concluida })) }),
  extra: r => r.aviso_lgpd ? <div className="aviso">{r.aviso_lgpd}</div> : null,
  acoes: [transicao('investigar', { quando: r => r.status === 'ABERTO' }), transicao('conter', { quando: r => r.status === 'EM_INVESTIGACAO' }),
    transicao('erradicar', { quando: r => r.status === 'CONTIDO' }), transicao('encerrar', { quando: r => r.status === 'ERRADICADO' }),
    transicao('cancelar', { quando: r => ['ABERTO', 'EM_INVESTIGACAO'].includes(r.status), motivo: 'Motivo do cancelamento', perigo: true })],
}
export const IncidentesSeguranca = () => <TelaCrud def={DEF_INC} />

// ---- Recertificação e desligamento (ERP-0368) ---------------------------------------------------------------

const DEF_DESL: Def = {
  titulo: 'Recertificação e desligamento', base: '/seguranca/desligamentos',
  descricao: 'Fotografa os acessos do usuário; o conferente RH/gestor confere e a execução revoga acessos, temporários, exceções, sessões, MFA e vínculos externos, inativando o usuário.',
  colunas: [['usuario', 'Usuário'], ['data_efetiva', 'Data efetiva', r => dataBR(r.data_efetiva)], ['conferente', 'Conferente'], ['solicitante', 'Solicitante'], ['status', 'Situação']],
  novo: () => ({ data_efetiva: hoje(), revogar_sessoes: true, revogar_tokens: true, ambiente: 'PRODUCAO', motivo_alteracao: '' }), editavel: r => r.status === 'RASCUNHO',
  secoes: [CTX(), { titulo: '01 · Identificação e operação', campos: [{ k: 'usuario_id', r: 'Usuário', t: 'usuario', req: true, span: 2 }, { k: 'data_efetiva', r: 'Data efetiva', t: 'date', req: true },
    { k: 'revogar_sessoes', r: 'Revogar sessões', t: 'check' }, { k: 'revogar_tokens', r: 'Revogar tokens, MFA e SSO', t: 'check', span: 2 },
    { k: 'transferir_tarefas_para_id', r: 'Transferir tarefas e credenciais para', t: 'usuario', span: 2 }]},
    { titulo: '04 · Conferência', campos: [{ k: 'conferente_rh_gestor_id', r: 'Conferente RH/gestor', t: 'usuario', req: true, span: 2 }]},
    { titulo: '07 · Processo e aprovação', campos: [{ k: 'motivo_alteracao', r: 'Motivo da alteração', t: 'textarea', req: true }]}],
  grades: [{ k: 'sistemas', titulo: '08 · Sistemas', ro: true, nova: () => ({}), colunas: [{ k: 'aplicacao', r: 'Aplicação' }, { k: 'acesso_antigo', r: 'Acesso antigo' }, { k: 'acao', r: 'Ação' }, { k: 'resultado', r: 'Resultado' }] }],
  acoes: [{ rotulo: 'Conferir', caminho: r => `/seguranca/desligamentos/${r.id}/conferir`, quando: r => r.status === 'RASCUNHO' },
    { rotulo: 'Executar desligamento', caminho: r => `/seguranca/desligamentos/${r.id}/executar`, quando: r => r.status === 'CONFERIDO', confirmar: 'Executar? O usuário será inativado e todos os acessos revogados.', perigo: true },
    { rotulo: 'Cancelar', caminho: r => `/seguranca/desligamentos/${r.id}/cancelar`, quando: r => ['RASCUNHO', 'CONFERIDO'].includes(r.status), motivo: 'Motivo do cancelamento', perigo: true }],
}
export const Desligamentos = () => <TelaCrud def={DEF_DESL} />
