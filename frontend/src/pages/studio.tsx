// claude-2 — Studio de projetos: central de projetos de interiores. O projeto é privado: só o dono, o administrador
// e os colegas que o dono convidar (para ver ou editar) enxergam. Sem aprovação: o trabalho acontece numa cena em
// edição; "salvar versão" congela uma cópia que dá para comparar e restaurar a qualquer momento.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, dataBR, getColigada, getFilial, getToken } from '../api'
import Modal from '../components/Modal'

const S = '/studio'
const STATUS_PROJETO: Record<string, string> = { ABERTO: 'Aberto', EM_ANDAMENTO: 'Em andamento', ARQUIVADO: 'Arquivado' }
const COR_PROJETO: Record<string, string> = { ABERTO: 'ABERTO', EM_ANDAMENTO: 'EM_APROVACAO', ARQUIVADO: '' }
const PAPEIS: Record<string, string> = { DONO: 'Dono', ADMIN: 'Administrador', EDITAR: 'Pode editar', VER: 'Só vê' }
const FINALIDADES: Record<string, string> = {
  FOTO: 'Foto', PLANTA: 'Planta', MEDICAO: 'Medição', CONTRATO: 'Contrato', MODELO_3D: 'Modelo 3D', RENDER: 'Render',
  DOCUMENTO: 'Documento', OUTRO: 'Outro',
}
const COMANDOS: Record<string, string> = {
  'no.criar': 'Criou', 'no.transformar': 'Moveu/girou', 'no.dimensionar': 'Redimensionou', 'no.propriedades': 'Alterou propriedades',
  'no.renomear': 'Renomeou', 'no.visibilidade': 'Mostrou/ocultou', 'no.bloquear': 'Travou/destravou', 'no.reparentar': 'Mudou de lugar na árvore',
  'no.remover': 'Removeu', 'no.remover_lista': 'Removeu vários', 'no.restaurar': 'Restaurou', 'no.duplicar': 'Duplicou',
  'no.material': 'Trocou material', 'componente.ajustar': 'Ajustou componente', 'ambiente.importar': 'Trouxe ambiente 3D',
}
const novoId = () => (crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`).replace(/-/g, '')
const m2 = (n: number) => n.toFixed(2).replace('.', ',')
const fmtValor = (v: any) => v == null ? '' : Array.isArray(v) ? v.map(x => String(x).replace('.', ',')).join(' × ') : typeof v === 'boolean' ? (v ? 'sim' : 'não') : String(v)

// ---- central de projetos -------------------------------------------------------------------------------------------

export default function StudioProjetos() {
  const [lista, setLista] = useState<any[]>([])
  const [busca, setBusca] = useState('')
  const [arquivados, setArquivados] = useState(false)
  const [erro, setErro] = useState('')
  const [novo, setNovo] = useState(false)
  const carregar = useCallback(() => {
    const q = new URLSearchParams()
    if (busca.trim()) q.set('busca', busca.trim())
    if (arquivados) q.set('arquivados', 'true')
    api<any[]>(`${S}/projetos?${q}`).then(l => { setLista(l); setErro('') }).catch(e => setErro(e.message))
  }, [busca, arquivados])
  useEffect(() => { const t = setTimeout(carregar, 250); return () => clearTimeout(t) }, [carregar])
  return <>
    <div className="topo"><h1>Projetos de interiores <span className="status EM_APROVACAO">fase de testes</span></h1>
      <div className="botoes"><button className="primario" onClick={() => setNovo(true)}>Novo projeto</button></div></div>
    <p className="muted">Cada projeto é de quem o criou: só você, os colegas que você convidar e o administrador do sistema enxergam. Medidas em milímetros; salve versões para guardar cada proposta.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>Buscar<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Código, nome ou cliente" /></label>
      <label className="check"><input type="checkbox" checked={arquivados} onChange={e => setArquivados(e.target.checked)} /> Incluir arquivados</label>
    </div>
    <div className="tabela"><table><thead><tr><th>Código</th><th>Projeto</th><th>Cliente</th><th>Situação</th><th>Dono</th><th>Seu acesso</th><th>Atualizado</th></tr></thead><tbody>
      {lista.map(p => <tr key={p.id}><td><Link to={`/studio/projetos/${p.id}`}>{p.codigo}</Link></td><td>{p.nome}</td><td>{p.cliente}</td>
        <td><span className={`status ${COR_PROJETO[p.status] ?? ''}`}>{STATUS_PROJETO[p.status] ?? p.status}</span></td><td>{p.dono}</td>
        <td>{PAPEIS[p.meu_papel] ?? ''}</td><td>{dataBR(p.atualizado_em)}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">{busca ? 'Nenhum projeto com esse filtro.' : 'Nenhum projeto ainda. Crie o primeiro em "Novo projeto".'}</div>}</div>
    {novo && <CadastroProjeto aoFechar={() => setNovo(false)} />}
  </>
}

// ---- cadastro ---------------------------------------------------------------------------------

function CadastroProjeto({ projeto, aoFechar, aoSalvar }: { projeto?: any; aoFechar: () => void; aoSalvar?: (p: any) => void }) {
  const navegar = useNavigate()
  const [clientes, setClientes] = useState<any[]>([])
  const [dossies, setDossies] = useState<any[]>([])
  const [filtroCliente, setFiltroCliente] = useState('')
  const [erro, setErro] = useState('')
  const [salvando, setSalvando] = useState(false)
  const [chave] = useState(novoId)  // idempotência: clicar duas vezes não cria dois projetos
  const [f, setF] = useState(() => ({
    nome: projeto?.nome ?? '', descricao: projeto?.descricao ?? '', cliente_id: projeto?.cliente_id ?? null as number | null,
    cliente_provisorio: projeto?.cliente_provisorio ?? '', dossie_id: projeto?.dossie_id ?? null as number | null,
    cep: projeto?.local_obra?.cep ?? '', logradouro: projeto?.local_obra?.logradouro ?? '', numero: projeto?.local_obra?.numero ?? '',
    bairro: projeto?.local_obra?.bairro ?? '', cidade: projeto?.local_obra?.cidade ?? '', uf: projeto?.local_obra?.uf ?? '',
  }))
  useEffect(() => {
    api<any[]>('/cadastros/parceiros?ativo=true&eh_cliente=true').then(setClientes).catch(() => setClientes([]))
    api<any[]>('/comercial/dossies').then(setDossies).catch(() => setDossies([]))
  }, [])
  const filtrados = useMemo(() => {
    const t = filtroCliente.trim().toLowerCase()
    return (t ? clientes.filter(c => `${c.nome} ${c.cpf_cnpj ?? ''}`.toLowerCase().includes(t)) : clientes).slice(0, 50)
  }, [clientes, filtroCliente])
  const dossiesDoCliente = dossies.filter(d => !f.cliente_id || d.cliente_id === f.cliente_id)
  const salvar = async () => {
    setSalvando(true)
    const local = Object.fromEntries(Object.entries({ cep: f.cep, logradouro: f.logradouro, numero: f.numero, bairro: f.bairro, cidade: f.cidade, uf: f.uf.toUpperCase() })
      .filter(([, v]) => String(v).trim()))
    const corpo: any = { nome: f.nome, descricao: f.descricao || null, cliente_id: f.cliente_id, cliente_provisorio: f.cliente_id ? null : f.cliente_provisorio || null,
      dossie_id: f.dossie_id, local_obra: Object.keys(local).length ? local : null }
    try {
      if (projeto) aoSalvar?.(await api(`${S}/projetos/${projeto.id}`, { method: 'PUT', body: { ...corpo, versao: projeto.versao } }))
      else { const p = await api<any>(`${S}/projetos`, { body: { ...corpo, chave_idempotencia: chave } }); navegar(`/studio/projetos/${p.id}`) }
      aoFechar()
    } catch (e: any) { setErro(e.message) } finally { setSalvando(false) }
  }
  const valido = f.nome.trim().length >= 3 && (f.cliente_id || f.cliente_provisorio.trim().length >= 3)
  return <Modal titulo={projeto ? `Cadastro do projeto ${projeto.codigo}` : 'Novo projeto'} onFechar={aoFechar}>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label className="span4">Nome do projeto<input value={f.nome} maxLength={150} onChange={e => setF({ ...f, nome: e.target.value })} placeholder="Ex.: Apartamento Ponta Negra — torre 2" /></label>
      <label className="span2">Buscar cliente<input value={filtroCliente} onChange={e => setFiltroCliente(e.target.value)} placeholder="Nome ou CPF/CNPJ" /></label>
      <label className="span2">Cliente do cadastro<select value={f.cliente_id ?? ''} onChange={e => setF({ ...f, cliente_id: e.target.value ? +e.target.value : null, dossie_id: null })}>
        <option value="">— ainda sem cadastro —</option>{filtrados.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}
        {f.cliente_id && !filtrados.some(c => c.id === f.cliente_id) && <option value={f.cliente_id}>{projeto?.cliente ?? `Cliente ${f.cliente_id}`}</option>}</select></label>
      {!f.cliente_id && <label className="span4">Cliente provisório<input value={f.cliente_provisorio} maxLength={150} onChange={e => setF({ ...f, cliente_provisorio: e.target.value })} placeholder="Nome de quem ainda não está no cadastro" />
        <span className="muted">Use enquanto o cliente não tem cadastro; depois vincule ao cadastro.</span></label>}
      <label className="span4">Dossiê comercial (opcional)<select value={f.dossie_id ?? ''} onChange={e => setF({ ...f, dossie_id: e.target.value ? +e.target.value : null })}>
        <option value="">— sem dossiê —</option>{dossiesDoCliente.map(d => <option key={d.id} value={d.id}>{d.codigo} · {d.nome_projeto}</option>)}</select></label>
      <label className="span1">CEP<input value={f.cep} maxLength={9} onChange={e => setF({ ...f, cep: e.target.value })} /></label>
      <label className="span3">Endereço da obra<input value={f.logradouro} maxLength={150} onChange={e => setF({ ...f, logradouro: e.target.value })} /></label>
      <label className="span1">Número<input value={f.numero} maxLength={20} onChange={e => setF({ ...f, numero: e.target.value })} /></label>
      <label className="span1">Bairro<input value={f.bairro} maxLength={80} onChange={e => setF({ ...f, bairro: e.target.value })} /></label>
      <label className="span1">Cidade<input value={f.cidade} maxLength={80} onChange={e => setF({ ...f, cidade: e.target.value })} /></label>
      <label className="span1">UF<input value={f.uf} maxLength={2} onChange={e => setF({ ...f, uf: e.target.value })} /></label>
      <label className="span4">Descrição<textarea value={f.descricao} maxLength={4000} rows={3} onChange={e => setF({ ...f, descricao: e.target.value })} /></label>
    </div>
    <div className="botoes"><button onClick={aoFechar}>Cancelar</button>
      <button className="primario" disabled={!valido || salvando} onClick={salvar}>{projeto ? 'Salvar' : 'Criar projeto'}</button></div>
  </Modal>
}

// ---- página do projeto ---------------------------------------------------------------------------------------------

async function baixar(id: number, nome: string) {
  const h: Record<string, string> = { Authorization: `Bearer ${getToken()}` }
  const col = getColigada(), fil = getFilial()
  if (col) h['X-Coligada-Id'] = col
  if (fil) h['X-Filial-Id'] = fil
  const r = await fetch(`/api${S}/arquivos/${id}/baixar`, { headers: h })
  if (!r.ok) throw new Error('Não foi possível baixar o arquivo')
  const url = URL.createObjectURL(await r.blob())
  const a = document.createElement('a'); a.href = url; a.download = nome; a.click()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}

export function ProjetoStudio() {
  const { id } = useParams()
  const navegar = useNavigate()
  const [p, setP] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')
  const [aba, setAba] = useState<'ambientes' | 'versoes' | 'pessoas' | 'historico' | 'arquivos' | 'renders' | 'engenharia' | 'promob'>('ambientes')
  const [modal, setModal] = useState<null | 'cadastro' | 'arquivar' | { restaurar: any }>(null)
  const carregar = useCallback(() => api<any>(`${S}/projetos/${id}`).then(d => { setP(d); setErro('') }).catch(e => setErro(e.message)), [id])
  useEffect(() => { carregar() }, [carregar])

  const executar = async (fn: () => Promise<any>, okMsg?: string) => {
    try { const r = await fn(); if (r?.id && r?.codigo) setP(r); else await carregar(); setErro(''); if (okMsg) setAviso(okMsg) }
    catch (e: any) { setErro(e.message); if (/recarregue/.test(e.message)) carregar() }
  }

  if (!p) return erro ? <div className="erro">{erro}</div> : <p className="muted">Carregando…</p>
  const rev = p.revisao_atual
  const gere = p.meu_papel === 'DONO' || p.meu_papel === 'ADMIN'
  const edita = gere || p.meu_papel === 'EDITAR'
  const ativo = p.status !== 'ARQUIVADO'
  return <>
    <div className="topo"><h1><Link to="/studio/projetos" className="muted">Projetos</Link> › {p.codigo} · {p.nome}</h1>
      <div className="botoes">
        <button className="primario" onClick={() => navegar(`/studio/projetos/${p.id}/editor`)}>{edita && ativo ? 'Abrir editor' : 'Ver em 3D'}</button>
        {edita && <button onClick={() => setModal('cadastro')} disabled={!ativo}>Editar cadastro</button>}
        <button onClick={() => executar(async () => { const n = await api<any>(`${S}/projetos/${p.id}/duplicar`, { method: 'POST' }); navegar(`/studio/projetos/${n.id}`); return n }, 'Cópia criada: você é o dono dela')}>Duplicar</button>
        {gere && (ativo
          ? <button className="perigo" onClick={() => setModal('arquivar')}>Arquivar</button>
          : <button onClick={() => executar(() => api(`${S}/projetos/${p.id}/reativar`, { method: 'POST' }), 'Projeto reativado')}>Reativar</button>)}
      </div></div>
    <p className="muted"><span className={`status ${COR_PROJETO[p.status] ?? ''}`}>{STATUS_PROJETO[p.status] ?? p.status}</span> Cliente: {p.cliente}
      {p.dossie && <> · Dossiê {p.dossie}</>}{p.local_obra?.cidade && <> · {[p.local_obra.logradouro, p.local_obra.numero, p.local_obra.bairro, p.local_obra.cidade, p.local_obra.uf].filter(Boolean).join(', ')}</>}
      {' '}· Dono: {p.dono} · Seu acesso: {PAPEIS[p.meu_papel] ?? '—'}{!ativo && p.motivo_arquivamento && <> · Arquivado: {p.motivo_arquivamento}</>}</p>
    {erro && <div className="erro">{erro}</div>}
    {aviso && !erro && <div className="ok" onClick={() => setAviso('')}>{aviso}</div>}

    {rev && <div className="card stu-revisao">
      <div><b>Em edição</b> <span className="muted">versão da cena {rev.versao_cena} · {p.versoes.length} {p.versoes.length === 1 ? 'versão salva' : 'versões salvas'}</span></div>
      <p className="muted">Todas as mudanças ficam registradas e podem ser desfeitas no editor. Salve uma versão para guardar uma proposta.</p>
    </div>}

    <div className="abas">{([['ambientes', 'Ambientes'], ['promob', 'Promob'], ['engenharia', 'Engenharia'], ['renders', 'Renders'], ['versoes', 'Versões'], ['pessoas', 'Pessoas'], ['historico', 'Histórico'], ['arquivos', 'Arquivos']] as const).map(([k, r]) =>
      <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}</div>

    {aba === 'ambientes' && <div className="tabela"><table><thead><tr><th>Ambiente</th><th className="num">Área (m²)</th></tr></thead><tbody>
      {p.ambientes.map((a: any) => <tr key={a.chave}><td>{a.nome}</td><td className="num">{m2(a.area_m2)}</td></tr>)}
    </tbody></table>{!p.ambientes.length && <div className="vazio">Nenhum ambiente ainda. Abra o editor e crie um ambiente ou traga um do Ambientes 3D.</div>}</div>}
    {aba === 'versoes' && <Versoes p={p} podeRestaurar={edita && ativo} aoRestaurar={v => setModal({ restaurar: v })} />}
    {aba === 'pessoas' && <Pessoas p={p} gere={gere} aoMudar={setP} />}
    {aba === 'historico' && <Historico projetoId={p.id} versao={`${rev?.id}-${rev?.versao_cena}`} />}
    {aba === 'arquivos' && <Arquivos p={p} podeEnviar={edita && ativo} aoMudar={setP} />}
    {aba === 'renders' && <Renders p={p} />}
    {aba === 'promob' && <Promob p={p} podeEnviar={edita && ativo} aoMudar={carregar} />}
    {aba === 'engenharia' && rev && <Engenharia p={p} revisaoId={rev.id} />}

    {modal === 'cadastro' && <CadastroProjeto projeto={p} aoFechar={() => setModal(null)} aoSalvar={setP} />}
    {modal === 'arquivar' && <Motivo titulo={`Arquivar ${p.codigo}`} rotulo="Motivo do arquivamento" aoFechar={() => setModal(null)}
      aoConfirmar={motivo => { setModal(null); executar(() => api(`${S}/projetos/${p.id}/arquivar`, { body: { motivo } }), 'Projeto arquivado') }} />}
    {modal && typeof modal === 'object' && 'restaurar' in modal && <Modal titulo={`Restaurar "${modal.restaurar.nome}"`} onFechar={() => setModal(null)} estreito>
      <p>O que está em edição agora vira uma versão salva ("Antes de restaurar…"), e você passa a editar uma cópia desta versão. Nada se perde.</p>
      <div className="botoes"><button onClick={() => setModal(null)}>Cancelar</button>
        <button className="primario" onClick={() => { const v = modal.restaurar; setModal(null); executar(() => api(`${S}/revisoes/${v.id}/restaurar`, { method: 'POST' }), `Versão "${v.nome}" restaurada`) }}>Restaurar</button></div>
    </Modal>}
  </>
}

function Motivo({ titulo, rotulo, inicial = '', minimo = 5, aoFechar, aoConfirmar }: { titulo: string; rotulo: string; inicial?: string; minimo?: number; aoFechar: () => void; aoConfirmar: (t: string) => void }) {
  const [t, setT] = useState(inicial)
  return <Modal titulo={titulo} onFechar={aoFechar} estreito>
    <div className="form"><label className="span4">{rotulo}<textarea value={t} rows={3} maxLength={300} onChange={e => setT(e.target.value)} autoFocus /></label></div>
    {t.trim().length < minimo && <p className="muted">Pelo menos {minimo} caracteres.</p>}
    <div className="botoes"><button onClick={aoFechar}>Cancelar</button><button className="primario" disabled={t.trim().length < minimo} onClick={() => aoConfirmar(t.trim())}>Confirmar</button></div>
  </Modal>
}

function Versoes({ p, podeRestaurar, aoRestaurar }: { p: any; podeRestaurar: boolean; aoRestaurar: (v: any) => void }) {
  const opcoes = useMemo(() => [...(p.revisao_atual ? [{ ...p.revisao_atual, nome: 'Em edição (atual)' }] : []), ...p.versoes], [p])
  const [de, setDe] = useState<number | ''>(p.versoes[0]?.id ?? '')
  const [para, setPara] = useState<number | ''>(p.revisao_atual?.id ?? '')
  const [cmp, setCmp] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    setCmp(null); setErro('')
    if (de && para && de !== para) api(`${S}/revisoes/${de}/comparar/${para}`).then(setCmp).catch(e => setErro(e.message))
  }, [de, para])
  return <>
    <div className="tabela"><table><thead><tr><th className="num">Nº</th><th>Versão</th><th>Salva</th><th>Código do conteúdo</th><th></th></tr></thead><tbody>
      {p.versoes.map((v: any) => <tr key={v.id}><td className="num">{v.sequencia}</td><td>{v.nome}</td><td>{dataBR(v.salva_em)} · {v.salva_por}</td>
        <td className="muted">{v.hash_conteudo?.slice(0, 12)}</td>
        <td className="botoes">{podeRestaurar && <button className="pequeno" onClick={() => aoRestaurar(v)}>Restaurar</button>}</td></tr>)}
    </tbody></table>{!p.versoes.length && <div className="vazio">Nenhuma versão salva. No editor, use "Salvar versão" para guardar uma proposta.</div>}</div>
    {opcoes.length > 1 && <>
      <h3>Comparar</h3>
      <div className="filtros">
        <label>De<select value={de} onChange={e => setDe(e.target.value ? +e.target.value : '')}>{opcoes.map((r: any) => <option key={r.id} value={r.id}>{r.nome}</option>)}</select></label>
        <label>Para<select value={para} onChange={e => setPara(e.target.value ? +e.target.value : '')}>{opcoes.map((r: any) => <option key={r.id} value={r.id}>{r.nome}</option>)}</select></label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {cmp && <div className="tabela"><table><thead><tr><th>Item</th><th>Situação</th><th>O que mudou</th><th>Antes</th><th>Depois</th></tr></thead><tbody>
        {cmp.itens.flatMap((a: any) => a.mudancas.length
          ? a.mudancas.map((m: any, i: number) => <tr key={`${a.chave}-${i}`}><td>{i === 0 ? a.nome : ''}</td><td>{i === 0 ? a.situacao.toLowerCase() : ''}</td>
            <td>{m.campo}{m.detalhe && <span className="muted"> · {m.detalhe}</span>}</td><td>{fmtValor(m.antes)}</td><td>{fmtValor(m.depois)}</td></tr>)
          : [<tr key={a.chave}><td>{a.nome}</td><td>{a.situacao.toLowerCase()}</td><td colSpan={3} /></tr>])}
      </tbody></table>{!cmp.itens.length && <div className="vazio">As duas versões são iguais.</div>}</div>}
    </>}
  </>
}

function Pessoas({ p, gere, aoMudar }: { p: any; gere: boolean; aoMudar: (p: any) => void }) {
  const [busca, setBusca] = useState('')
  const [achados, setAchados] = useState<any[]>([])
  const [papel, setPapel] = useState('VER')
  const [erro, setErro] = useState('')
  useEffect(() => {
    if (!gere || busca.trim().length < 2) { setAchados([]); return }
    const t = setTimeout(() => api<any[]>(`${S}/usuarios?busca=${encodeURIComponent(busca.trim())}`).then(setAchados).catch(() => setAchados([])), 250)
    return () => clearTimeout(t)
  }, [busca, gere])
  const convidar = (uid: number, pp: string) => api(`${S}/projetos/${p.id}/participantes`, { method: 'PUT', body: { usuario_id: uid, papel: pp } })
    .then(r => { aoMudar(r); setErro(''); setBusca('') }).catch(e => setErro(e.message))
  const tirar = (uid: number) => api(`${S}/projetos/${p.id}/participantes/${uid}`, { method: 'DELETE' }).then(r => { aoMudar(r); setErro('') }).catch(e => setErro(e.message))
  return <>
    <p className="muted">Quem enxerga este projeto: o dono ({p.dono}), o administrador do sistema e as pessoas abaixo. Mais ninguém vê o projeto, nem na lista.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Pessoa</th><th>Acesso</th><th></th></tr></thead><tbody>
      {p.participantes.map((x: any) => <tr key={x.usuario_id}><td>{x.nome}</td>
        <td>{gere ? <select value={x.papel} onChange={e => convidar(x.usuario_id, e.target.value)}><option value="VER">Só vê</option><option value="EDITAR">Pode editar</option></select> : PAPEIS[x.papel]}</td>
        <td className="botoes">{gere && <button className="pequeno perigo" onClick={() => tirar(x.usuario_id)}>Tirar acesso</button>}</td></tr>)}
    </tbody></table>{!p.participantes.length && <div className="vazio">Ninguém convidado.</div>}</div>
    {gere && <>
      <h3>Convidar colega</h3>
      <div className="filtros">
        <label>Buscar pessoa<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Nome ou e-mail" /></label>
        <label>Acesso<select value={papel} onChange={e => setPapel(e.target.value)}><option value="VER">Só vê</option><option value="EDITAR">Pode editar</option></select></label>
      </div>
      {achados.length > 0 && <div className="tabela"><table><tbody>
        {achados.filter(u => !p.participantes.some((x: any) => x.usuario_id === u.id) && u.id !== p.dono_id).map(u =>
          <tr key={u.id}><td>{u.nome}</td><td className="muted">{u.email}</td><td><button className="pequeno" onClick={() => convidar(u.id, papel)}>Convidar</button></td></tr>)}
      </tbody></table></div>}
      <p className="muted">O convidado recebe um aviso no sino com o link do projeto.</p>
    </>}
  </>
}

const brl = (v: number | null | undefined) => v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const modeloPromob = (d: string) => /gaveteiro/i.test(d) ? 'generico:BALCAO' : /armario|balcao|arm[áa]rio|balc[ãa]o/i.test(d) ? 'generico:ARMARIO' : 'generico:CAIXA'

function Promob({ p, podeEnviar, aoMudar }: { p: any; podeEnviar: boolean; aoMudar: () => void }) {
  const [lista, setLista] = useState<any[]>([])
  const [aberta, setAberta] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [expandidos, setExpandidos] = useState<Set<string>>(new Set())
  const carregar = () => api<any[]>(`${S}/projetos/${p.id}/promob`).then(l => { setLista(l); if (l[0] && !aberta) abrir(l[0].id) }).catch(e => setErro(e.message))
  const abrir = (id: number) => api<any>(`${S}/promob/${id}`).then(setAberta).catch(e => setErro(e.message))
  useEffect(() => { carregar() }, [p.id])  // eslint-disable-line react-hooks/exhaustive-deps
  const enviar = async (f: File) => {
    setEnviando(true)
    try { const fd = new FormData(); fd.append('arquivo', f); const r = await api<any>(`${S}/projetos/${p.id}/promob`, { form: fd }); setAberta(r); setErro(''); await carregar() }
    catch (e: any) { setErro(e.message) } finally { setEnviando(false) }
  }
  // coloca cada módulo (item com peças) na cena, alinhados; o pacote do Promob não traz onde cada um fica
  const paraCena = async () => {
    if (!aberta) return
    try {
      const rev = p.revisao_atual.id
      let c = await api<any>(`${S}/revisoes/${rev}/cena`)
      let v = c.revisao.versao_cena
      const cmd = async (tipo: string, dados: any) => { const r = await api<any>(`${S}/revisoes/${rev}/comandos`, { body: { comando_id: crypto.randomUUID().replace(/-/g, ''), tipo, dados, versao_base: v } }); v = r.versao; return r }
      const mods = aberta.dados.grupos.flat().filter((i: any) => i.filhos.length && i.largura && i.altura && i.profundidade)
      let amb = c.nos.find((n: any) => n.tipo === 'AMBIENTE')
      if (!amb) {
        const pav = c.nos.find((n: any) => n.tipo === 'PAVIMENTO')
        const largura = Math.max(3000, Math.min(15000, mods.reduce((s: number, m: any) => s + m.largura + 50, 200)))
        const r = await cmd('no.criar', { tipo: 'AMBIENTE', pai: pav.chave, nome: aberta.ambiente || 'Importado do Promob', propriedades: { contorno_mm: [[0, 0], [largura, 0], [largura, 4000], [0, 4000]], pe_direito_mm: 2700 } })
        amb = { chave: r.chave, propriedades: { contorno_mm: [[0, 0], [largura, 0], [largura, 4000], [0, 4000]] } }
      }
      const W = Math.max(...amb.propriedades.contorno_mm.map((q: number[]) => q[0]))
      let x = 100, y = 100, linha = 0
      for (const m of mods) {
        if (x + m.largura > W - 100) { x = 100; y += linha + 300; linha = 0 }
        const sup = /superior|a[ée]reo/i.test(m.descricao)
        await cmd('no.criar', { tipo: 'OBJETO', pai: amb.chave, nome: `${m.descricao} · ${m.referencia}`.slice(0, 120), modelo: modeloPromob(m.descricao),
          posicao_mm: [x + m.largura / 2, y + m.profundidade / 2, sup ? 1450 : 0], dimensoes_mm: [m.largura, m.profundidade, m.altura],
          propriedades: { origem_promob: { referencia: m.referencia, guid: m.guid, listagem: aberta.id }, colisao: 'LIVRE' } })
        x += m.largura + 50; linha = Math.max(linha, m.profundidade)
      }
      setAviso(`${mods.length} módulo(s) colocados na cena, alinhados: abra o editor e arraste cada um para o lugar.`); setErro(''); aoMudar()
    } catch (e: any) { setErro(e.message) }
  }
  const alterna = (k: string) => setExpandidos(s => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n })
  const Linha = ({ i, k, nivel }: { i: any; k: string; nivel: number }) => <>
    <tr className={nivel ? 'stu-sub' : ''}>
      <td style={{ paddingLeft: 8 + nivel * 18 }}>{i.filhos.length > 0 && <button className="stu-seta" onClick={() => alterna(k)}>{expandidos.has(k) ? '▾' : '▸'}</button>}{i.descricao}
        {i.posicao && <span className="muted"> · pos. {i.posicao}</span>}</td>
      <td>{i.referencia}</td><td className="num">{[i.largura, i.altura, i.profundidade].map((v: number) => v == null ? '—' : Math.round(v)).join(' × ')}</td>
      <td className="num">{(i.quantidade ?? 0).toLocaleString('pt-BR')} {i.unidade}</td><td>{i.cor}</td><td className="num">{brl(i.preco_orcamento)}</td>
    </tr>
    {expandidos.has(k) && i.filhos.map((f: any, j: number) => <Linha key={`${k}.${j}`} i={f} k={`${k}.${j}`} nivel={nivel + 1} />)}
  </>
  const d = aberta?.dados
  const dif = aberta && aberta.total_listagem != null && aberta.total_orcamento != null ? Math.round((aberta.total_listagem - aberta.total_orcamento) * 100) / 100 : 0
  return <>
    <p className="muted">Importe o pacote do Promob (.pct, .zip ou o .xml da listagem). Ele traz o pedido ao fabricante (módulos, peças, cores, ferragens e preços) e os desenhos das peças especiais; o 3D do Promob não vem no pacote.</p>
    {erro && <div className="erro">{erro}</div>}
    {aviso && !erro && <div className="ok" onClick={() => setAviso('')}>{aviso}</div>}
    {podeEnviar && <div className="filtros"><label className="botao">{enviando ? 'Lendo…' : 'Importar pacote do Promob'}<input type="file" hidden accept=".pct,.zip,.xml" disabled={enviando}
      onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) enviar(f) }} /></label>
      {lista.length > 1 && <label>Pacote<select value={aberta?.id ?? ''} onChange={e => abrir(+e.target.value)}>{lista.map(l => <option key={l.id} value={l.id}>{l.nome_arquivo}</option>)}</select></label>}</div>}
    {!lista.length && <div className="vazio">Nenhum pacote importado.</div>}
    {aberta && d && <>
      <div className="card stu-revisao">
        <div><b>{aberta.ambiente}</b> <span className="muted">Promob {aberta.versao_promob}{aberta.numero_pedido && ` · pedido ${aberta.numero_pedido}`} · {d.contagem.modulos} módulos, {d.contagem.complementos} complementos, {d.contagem.itens} linhas</span></div>
        <p className="muted">Total do Promob <b>{brl(aberta.total_listagem)}</b> · soma dos itens (orçamento) {brl(aberta.total_orcamento)} · preço de pedido ao fabricante {brl(aberta.total_pedido)}
          {Math.abs(dif) >= 0.01 && <> · <b>diferença de {brl(dif)}</b> que o Promob soma fora dos itens (ex.: frete ou ajuste)</>}</p>
        {podeEnviar && <div className="botoes"><button className="primario" onClick={paraCena}>Colocar os módulos na cena</button></div>}
      </div>
      <h3>Módulos e peças</h3>
      <div className="tabela"><table><thead><tr><th>Item</th><th>Referência</th><th className="num">L × A × P (mm)</th><th className="num">Qtd</th><th>Cor</th><th className="num">Orçamento</th></tr></thead><tbody>
        {d.grupos.flat().map((i: any, k: number) => i.filhos.length ? <Linha key={k} i={i} k={String(k)} nivel={0} /> : null)}
      </tbody></table></div>
      <h3>Complementos</h3>
      <div className="tabela"><table><thead><tr><th>Item</th><th>Referência</th><th className="num">L × A × P (mm)</th><th className="num">Qtd</th><th>Cor</th><th className="num">Orçamento</th></tr></thead><tbody>
        {d.grupos.flat().map((i: any, k: number) => !i.filhos.length ? <Linha key={k} i={i} k={String(k)} nivel={0} /> : null)}
      </tbody></table></div>
      {aberta.desenhos.length > 0 && <>
        <h3>Desenhos das peças especiais</h3>
        <div className="stu-chapas">{aberta.desenhos.map((g: any, k: number) => {
          const [x0, y0, x1, y1] = g.caixa, m = 80, w = x1 - x0 + 2 * m, h = y1 - y0 + 2 * m
          const Y = (y: number) => y1 + m - y  // inverte o eixo Y do DXF (y para cima)
          return <div key={k} className="stu-chapa"><b>Peça {k + 1}</b><span className="muted">cotas: {g.cotas_principais.join(' · ')} mm</span>
            <svg viewBox={`${x0 - m} ${0} ${w} ${h}`} role="img" aria-label={`Desenho ${k + 1}`}>
              {g.linhas.map((l: any, j: number) => <line key={`l${j}`} x1={l.p[0]} y1={Y(l.p[1])} x2={l.p[2]} y2={Y(l.p[3])} stroke={l.c === 'Shape' ? '#1A1A1A' : '#7C7562'} strokeWidth={l.c === 'Shape' ? 4 : 2} />)}
              {g.polilinhas.map((pl: any, j: number) => <polyline key={`p${j}`} points={pl.p.map((q: number[]) => `${q[0]},${Y(q[1])}`).join(' ')} fill="none" stroke="#1A1A1A" strokeWidth={4} />)}
              {g.textos.map((t: any, j: number) => <text key={`t${j}`} x={t.x} y={Y(t.y)} fontSize={t.h || 60} textAnchor="middle" fill="#7C7562"
                transform={t.a ? `rotate(${-t.a} ${t.x} ${Y(t.y)})` : undefined}>{t.t}</text>)}
            </svg></div>
        })}</div>
      </>}
    </>}
  </>
}

function Renders({ p }: { p: any }) {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`${S}/projetos/${p.id}/renders`).then(setLista).catch(e => setErro(e.message)) }, [p.id])
  const arq = (id: number) => p.arquivos.find((a: any) => a.id === id)
  const SIT: Record<string, string> = { PENDENTE: 'Aguardando', PROCESSANDO: 'Desenhando', CONCLUIDO: 'Pronto', FALHOU: 'Falhou', CANCELADO: 'Cancelado' }
  return <>
    <p className="muted">Cada render usa a cena congelada no momento do pedido (versão da cena indicada). Peça novos renders no editor (botão Render).</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Render</th><th>Tamanho</th><th className="num">Versão da cena</th><th>Situação</th><th>Pedido</th><th></th></tr></thead><tbody>
      {lista.map(r => <tr key={r.id}><td>{r.nome}</td><td>{r.largura} × {r.altura}</td><td className="num">{r.versao_cena}</td><td>{SIT[r.status] ?? r.status}</td>
        <td>{dataBR(r.criado_em)}</td><td>{r.arquivo_id && <button className="pequeno" onClick={() => baixar(r.arquivo_id, arq(r.arquivo_id)?.nome ?? `${r.nome}.jpg`).catch(e => setErro(e.message))}>Baixar</button>}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum render ainda.</div>}</div>
  </>
}

function Engenharia({ p, revisaoId }: { p: any; revisaoId: number }) {
  const [e, setE] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any>(`${S}/revisoes/${revisaoId}/engenharia`).then(setE).catch(x => setErro(x.message)) }, [revisaoId])
  const csv = async () => {
    const h: Record<string, string> = { Authorization: `Bearer ${getToken()}` }
    const col = getColigada(), fil = getFilial()
    if (col) h['X-Coligada-Id'] = col
    if (fil) h['X-Filial-Id'] = fil
    const r = await fetch(`/api${S}/revisoes/${revisaoId}/engenharia.csv`, { headers: h })
    const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = `lista-de-corte-${p.codigo}.csv`; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
  }
  if (erro) return <div className="erro">{erro}</div>
  if (!e) return <p className="muted">Calculando…</p>
  const mm = (v: number) => Math.round(v).toLocaleString('pt-BR')
  return <>
    <p className="muted">Gerado da versão em edição, só para móveis de fabricação homologada (balcão com gavetas e armário). Decoração e utensílios ficam na lista de compra e não entram na lista de corte.</p>
    {!e.moveis.length && <div className="vazio">Nenhum móvel fabricável no projeto ainda. No editor, insira um Balcão com gavetas ou um Armário.</div>}
    {e.moveis.length > 0 && <>
      <div className="botoes"><button onClick={() => csv().catch(x => setErro(x.message))}>Baixar lista de corte (CSV)</button></div>
      <p><b>{e.resumo.pecas}</b> peças · <b>{e.resumo.fita_m.toLocaleString('pt-BR')}</b> m de fita de borda · {Object.entries(e.resumo.area_m2).map(([m, a]: any) => `${m}: ${a.toLocaleString('pt-BR')} m²`).join(' · ')}</p>
      {e.moveis.map((m: any) => <section key={m.chave}>
        <h3>{m.nome} <span className="muted">({m.medidas_mm.map(mm).join(' × ')} mm)</span></h3>
        <div className="tabela"><table><thead><tr><th>Peça</th><th>Material</th><th className="num">Esp.</th><th className="num">Comprimento</th><th className="num">Largura</th><th className="num">Qtd</th><th className="num">Fita (mm)</th></tr></thead><tbody>
          {m.pecas.map((x: any, i: number) => <tr key={i}><td>{x.peca}</td><td>{x.material}</td><td className="num">{x.espessura}</td><td className="num">{mm(x.comprimento)}</td><td className="num">{mm(x.largura)}</td><td className="num">{x.qtd}</td><td className="num">{mm(x.fita_mm)}</td></tr>)}
          {m.pedra.map((x: any, i: number) => <tr key={`p${i}`}><td>{x.peca}</td><td>{x.material}</td><td className="num">30</td><td className="num">{mm(x.comprimento)}</td><td className="num">{mm(x.largura)}</td><td className="num">{x.qtd}</td><td className="num">—</td></tr>)}
        </tbody></table></div>
        <p className="muted">Ferragens: {m.ferragens.map((f: any) => `${f.qtd} × ${f.item}`).join(' · ')}</p>
      </section>)}
      <h3>Plano de corte</h3>
      <div className="stu-chapas">{e.chapas.map((ch: any, i: number) => ch.erro ? <div key={i} className="erro">{ch.erro}</div> : <div key={i} className="stu-chapa">
        <b>Chapa {i + 1} · {ch.material}</b><span className="muted">{mm(ch.largura)} × {mm(ch.altura)} mm · aproveitamento {ch.aproveitamento.toLocaleString('pt-BR')}%</span>
        <svg viewBox={`0 0 ${ch.largura} ${ch.altura}`} role="img" aria-label={`Chapa ${i + 1}`}>
          {ch.pecas.map((pc: any, k: number) => <g key={k}><rect className="peca" x={pc.x} y={pc.y} width={pc.w} height={pc.h} />
            {pc.w > 260 && pc.h > 80 && <text x={pc.x + 14} y={pc.y + 52}>{pc.peca}</text>}</g>)}
        </svg></div>)}</div>
    </>}
    <h3>Lista de compra e decoração</h3>
    <div className="tabela"><table><thead><tr><th>Item</th><th>Categoria</th><th className="num">Qtd</th><th>Onde</th></tr></thead><tbody>
      {e.decoracao.map((d: any, i: number) => <tr key={i}><td>{d.item}</td><td>{d.categoria}</td><td className="num">{d.qtd}</td><td>{d.onde.join(', ')}</td></tr>)}
    </tbody></table>{!e.decoracao.length && <div className="vazio">Nada além dos móveis fabricados.</div>}</div>
  </>
}

function Historico({ projetoId, versao }: { projetoId: number; versao: string }) {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api<any[]>(`${S}/projetos/${projetoId}/historico`).then(setLista).catch(() => setLista([])) }, [projetoId, versao])
  return <div className="tabela"><table><thead><tr><th>Onde</th><th className="num">Nº</th><th>Alteração</th><th>Detalhe</th><th>Quem</th><th>Quando</th></tr></thead><tbody>
    {lista.map(c => <tr key={c.id}><td>{c.revisao}</td><td className="num">{c.versao_resultado}</td><td>{c.desfaz ? 'Desfez' : COMANDOS[c.tipo] ?? c.tipo}{c.desfeito && <span className="muted"> · desfeito</span>}</td>
      <td>{c.dados.nome ?? c.dados.slot ?? c.dados.componente ?? ''}</td><td>{c.autor}</td><td>{dataBR(c.em)}</td></tr>)}
  </tbody></table>{!lista.length && <div className="vazio">Nenhuma alteração ainda.</div>}</div>
}

function Arquivos({ p, podeEnviar, aoMudar }: { p: any; podeEnviar: boolean; aoMudar: (p: any) => void }) {
  const [finalidade, setFinalidade] = useState('FOTO')
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [remover, setRemover] = useState<any | null>(null)
  const enviar = async (arquivo: File) => {
    setEnviando(true)
    try { const fd = new FormData(); fd.append('arquivo', arquivo); fd.append('finalidade', finalidade); aoMudar(await api(`${S}/projetos/${p.id}/arquivos`, { form: fd })); setErro('') }
    catch (e: any) { setErro(e.message) } finally { setEnviando(false) }
  }
  return <>
    {podeEnviar && <div className="filtros">
      <label>Tipo do arquivo<select value={finalidade} onChange={e => setFinalidade(e.target.value)}>{Object.entries(FINALIDADES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="botao">{enviando ? 'Enviando…' : 'Enviar arquivo'}<input type="file" hidden disabled={enviando}
        onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) enviar(f) }} /></label>
      <span className="muted">Até 100 MB por arquivo. Remover só desvincula: o conteúdo continua guardado como evidência.</span>
    </div>}
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Arquivo</th><th>Tipo</th><th className="num">MB</th><th>Enviado</th><th>Situação</th><th></th></tr></thead><tbody>
      {p.arquivos.map((f: any) => <tr key={f.id}><td>{f.nome}</td><td>{FINALIDADES[f.finalidade] ?? f.finalidade}</td><td className="num">{f.tamanho_mb.toFixed(2).replace('.', ',')}</td>
        <td>{dataBR(f.enviado_em)} · {f.enviado_por}</td><td>{f.status === 'ATIVO' ? 'Ativo' : `Removido: ${f.motivo_remocao}`}</td>
        <td className="botoes">{f.status === 'ATIVO' && <><button className="pequeno" onClick={() => baixar(f.id, f.nome).catch(e => setErro(e.message))}>Baixar</button>
          {podeEnviar && <button className="pequeno perigo" onClick={() => setRemover(f)}>Remover</button>}</>}</td></tr>)}
    </tbody></table>{!p.arquivos.length && <div className="vazio">Nenhum arquivo. Envie fotos do local, plantas, medições e contratos.</div>}</div>
    {remover && <Motivo titulo={`Remover ${remover.nome}`} rotulo="Motivo da remoção" aoFechar={() => setRemover(null)}
      aoConfirmar={motivo => { const f = remover; setRemover(null); api(`${S}/arquivos/${f.id}/remover`, { body: { motivo } }).then(aoMudar).catch(e => setErro(e.message)) }} />}
  </>
}
