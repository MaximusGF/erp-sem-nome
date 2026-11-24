// claude-2 — Studio de projetos (Design Studio, fase F1 — fundação): central de projetos de interiores, cadastro com
// cliente e local da obra, revisões com envio e aprovação pelo hash do conteúdo, ambientes da revisão por comandos
// com versão (conflito avisa e recarrega), desfazer, comparação entre revisões e arquivos do projeto.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, dataBR, getColigada, getFilial, getToken } from '../api'
import Modal from '../components/Modal'

const S = '/studio'
const STATUS_PROJETO: Record<string, string> = {
  ABERTO: 'Aberto', EM_ANDAMENTO: 'Em andamento', SUSPENSO: 'Suspenso', ENCERRADO: 'Encerrado', ARQUIVADO: 'Arquivado',
}
const STATUS_REVISAO: Record<string, [string, string]> = {
  RASCUNHO: ['Rascunho', ''], EM_ANALISE: ['Em análise', 'EM_APROVACAO'], APROVADA: ['Aprovada', 'CONCLUIDA'],
  DEVOLVIDA: ['Devolvida', 'REPROVADA'], SUBSTITUIDA: ['Substituída', ''],
}
const COR_PROJETO: Record<string, string> = { ABERTO: 'ABERTO', EM_ANDAMENTO: 'EM_APROVACAO', SUSPENSO: 'PARCIAL', ENCERRADO: 'CONCLUIDO', ARQUIVADO: '' }
const TIPOS = ['SALA', 'COZINHA', 'QUARTO', 'BANHEIRO', 'ESCRITORIO', 'SHOWROOM', 'OUTRO']
const FINALIDADES: Record<string, string> = {
  FOTO: 'Foto', PLANTA: 'Planta', MEDICAO: 'Medição', CONTRATO: 'Contrato', MODELO_3D: 'Modelo 3D', RENDER: 'Render',
  DOCUMENTO: 'Documento', OUTRO: 'Outro',
}
const COMANDOS: Record<string, string> = {
  'ambiente.criar': 'Ambiente criado', 'ambiente.renomear': 'Ambiente renomeado', 'ambiente.remover': 'Ambiente removido',
  'ambiente.restaurar': 'Ambiente restaurado', 'ambiente.importar': 'Ambiente importado', 'ambiente.editar': 'Edição no editor de ambientes',
}
const novoId = () => (crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`).replace(/-/g, '')
const m2 = (n: number) => n.toFixed(2).replace('.', ',')

function Revisao({ status }: { status: string }) {
  const [rot, cls] = STATUS_REVISAO[status] ?? [status, '']
  return <span className={`status ${cls}`}>{rot}</span>
}

// ---- central de projetos (CORE-01) --------------------------------------------------------------------------------

export default function StudioProjetos() {
  const [lista, setLista] = useState<any[]>([])
  const [busca, setBusca] = useState('')
  const [status, setStatus] = useState('')
  const [arquivados, setArquivados] = useState(false)
  const [erro, setErro] = useState('')
  const [novo, setNovo] = useState(false)
  const carregar = useCallback(() => {
    const q = new URLSearchParams()
    if (busca.trim()) q.set('busca', busca.trim())
    if (status) q.set('status', status)
    if (arquivados) q.set('arquivados', 'true')
    api<any[]>(`${S}/projetos?${q}`).then(l => { setLista(l); setErro('') }).catch(e => setErro(e.message))
  }, [busca, status, arquivados])
  useEffect(() => { const t = setTimeout(carregar, 250); return () => clearTimeout(t) }, [carregar])
  return <>
    <div className="topo"><h1>Projetos de interiores <span className="status EM_APROVACAO">fase de testes</span></h1>
      <div className="botoes"><button className="primario" onClick={() => setNovo(true)}>Novo projeto</button></div></div>
    <p className="muted">Cada projeto reúne o cliente, o local da obra, os ambientes em 3D e as revisões até a aprovação. Revisão aprovada não se altera: mudanças abrem uma nova revisão.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>Buscar<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Código, nome ou cliente" /></label>
      <label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas em aberto</option>
        {Object.entries(STATUS_PROJETO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="check"><input type="checkbox" checked={arquivados} onChange={e => setArquivados(e.target.checked)} /> Incluir arquivados</label>
    </div>
    <div className="tabela"><table><thead><tr><th>Código</th><th>Projeto</th><th>Cliente</th><th>Situação</th><th>Responsável</th><th>Atualizado</th></tr></thead><tbody>
      {lista.map(p => <tr key={p.id}><td><Link to={`/studio/projetos/${p.id}`}>{p.codigo}</Link></td><td>{p.nome}</td><td>{p.cliente}</td>
        <td><span className={`status ${COR_PROJETO[p.status] ?? ''}`}>{STATUS_PROJETO[p.status] ?? p.status}</span></td><td>{p.responsavel}</td><td>{dataBR(p.atualizado_em)}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">{busca || status ? 'Nenhum projeto com esse filtro.' : 'Nenhum projeto ainda. Crie o primeiro em "Novo projeto".'}</div>}</div>
    {novo && <CadastroProjeto aoFechar={() => setNovo(false)} />}
  </>
}

// ---- cadastro (CORE-02 e CORE-03) ---------------------------------------------------------------------------------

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
  const [aba, setAba] = useState<'ambientes' | 'revisoes' | 'historico' | 'arquivos'>('ambientes')
  const [modal, setModal] = useState<null | 'cadastro' | 'ambiente' | 'importar' | 'devolver' | 'mudanca' | 'arquivar' | { renomear: any }>(null)
  const carregar = useCallback(() => api<any>(`${S}/projetos/${id}`).then(d => { setP(d); setErro('') }).catch(e => setErro(e.message)), [id])
  useEffect(() => { carregar() }, [carregar])

  const rev = p?.revisao_atual
  const editavel = rev?.status === 'RASCUNHO' && p?.status !== 'ARQUIVADO'
  const executar = async (fn: () => Promise<any>, okMsg?: string) => {
    try { const r = await fn(); if (r?.id && r?.codigo) setP(r); else await carregar(); setErro(''); if (okMsg) setAviso(okMsg) }
    catch (e: any) { setErro(e.message); if (/recarregue/.test(e.message)) carregar() }
  }
  const comando = (tipo: string, dados: any, okMsg?: string) => executar(() =>
    api(`${S}/revisoes/${rev.id}/comandos`, { body: { comando_id: novoId(), tipo, dados, versao_base: rev.versao_cena } }), okMsg)

  if (!p) return erro ? <div className="erro">{erro}</div> : <p className="muted">Carregando…</p>
  return <>
    <div className="topo"><h1><Link to="/studio/projetos" className="muted">Projetos</Link> › {p.codigo} · {p.nome}</h1>
      <div className="botoes">
        <button onClick={() => setModal('cadastro')} disabled={p.status === 'ARQUIVADO'}>Editar cadastro</button>
        <button onClick={() => executar(async () => { const n = await api<any>(`${S}/projetos/${p.id}/duplicar`, { method: 'POST' }); navegar(`/studio/projetos/${n.id}`); return n })}>Duplicar</button>
        {p.status === 'ARQUIVADO'
          ? <button onClick={() => executar(() => api(`${S}/projetos/${p.id}/reativar`, { method: 'POST' }), 'Projeto reativado')}>Reativar</button>
          : <button className="perigo" onClick={() => setModal('arquivar')}>Arquivar</button>}
      </div></div>
    <p className="muted"><span className={`status ${COR_PROJETO[p.status] ?? ''}`}>{STATUS_PROJETO[p.status]}</span> Cliente: {p.cliente}
      {p.dossie && <> · Dossiê {p.dossie}</>}{p.local_obra?.cidade && <> · {[p.local_obra.logradouro, p.local_obra.numero, p.local_obra.bairro, p.local_obra.cidade, p.local_obra.uf].filter(Boolean).join(', ')}</>}
      {' '}· Responsável: {p.responsavel}{p.status === 'ARQUIVADO' && p.motivo_arquivamento && <> · Arquivado: {p.motivo_arquivamento}</>}</p>
    {erro && <div className="erro">{erro}</div>}
    {aviso && !erro && <div className="ok" onClick={() => setAviso('')}>{aviso}</div>}

    {rev && <div className="card stu-revisao">
      <div><b>Revisão {rev.sequencia}</b> <Revisao status={rev.status} /> <span className="muted">versão {rev.versao_cena}{rev.motivo && ` · ${rev.motivo}`}</span></div>
      <div className="botoes">
        {rev.status === 'RASCUNHO' && <button className="primario" disabled={!p.ambientes.length || p.status === 'ARQUIVADO'}
          onClick={() => executar(() => api(`${S}/revisoes/${rev.id}/enviar`, { method: 'POST' }), 'Revisão enviada para análise')}>Enviar para análise</button>}
        {rev.status === 'EM_ANALISE' && <>
          <button className="primario" onClick={() => executar(() => api(`${S}/revisoes/${rev.id}/decidir`, { body: { decisao: 'APROVAR', hash_conteudo: rev.hash_conteudo } }), 'Revisão aprovada')}>Aprovar</button>
          <button onClick={() => setModal('devolver')}>Devolver com ajustes</button></>}
        {rev.status === 'APROVADA' && !p.revisao_rascunho_id && p.status !== 'ARQUIVADO' && <button onClick={() => setModal('mudanca')}>Pedir mudança (nova revisão)</button>}
      </div>
      {rev.status === 'EM_ANALISE' && <p className="muted">Enviada por {rev.enviada_por} em {dataBR(rev.enviada_em)}. A decisão vale para o conteúdo enviado (código {rev.hash_conteudo?.slice(0, 12)}…); se algo mudar, a decisão é recusada.</p>}
      {rev.status === 'APROVADA' && <p className="muted">Aprovada por {rev.decidida_por} em {dataBR(rev.decidida_em)}. Não se altera: mudanças entram numa nova revisão.</p>}
    </div>}

    <div className="abas">{([['ambientes', 'Ambientes'], ['revisoes', 'Revisões'], ['historico', 'Histórico'], ['arquivos', 'Arquivos']] as const).map(([k, r]) =>
      <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}</div>

    {aba === 'ambientes' && <>
      {editavel && <div className="botoes"><button className="primario" onClick={() => setModal('ambiente')}>Novo ambiente</button>
        <button onClick={() => setModal('importar')}>Trazer ambiente existente</button>
        <button onClick={() => executar(() => api(`${S}/revisoes/${rev.id}/desfazer`, { body: { versao_base: rev.versao_cena } }), 'Última alteração desfeita')}>Desfazer</button></div>}
      <div className="tabela"><table><thead><tr><th>Ambiente</th><th>Tipo</th><th className="num">Área (m²)</th><th>Medidas</th><th></th></tr></thead><tbody>
        {p.ambientes.map((a: any) => <tr key={a.id}><td><Link to={`/comercial/ambientes/${a.id}`}>{a.nome}</Link></td><td>{a.tipo}</td>
          <td className="num">{m2(a.area)}</td><td>{({ VISUAL: 'Visual', CALIBRADO: 'Calibrado', TECNICO: 'Técnico' } as any)[a.nivel_medida] ?? a.nivel_medida}</td>
          <td className="botoes"><Link className="botao pequeno" to={`/comercial/ambientes/${a.id}`}>{editavel ? 'Abrir editor 3D' : 'Ver em 3D'}</Link>
            {editavel && <><button className="pequeno" onClick={() => setModal({ renomear: a })}>Renomear</button>
              <button className="pequeno perigo" onClick={() => comando('ambiente.remover', { ambiente_id: a.id }, `${a.nome} removido (dá para desfazer)`)}>Remover</button></>}</td></tr>)}
      </tbody></table>{!p.ambientes.length && <div className="vazio">{editavel ? 'Nenhum ambiente nesta revisão. Comece em "Novo ambiente" ou traga um ambiente já desenhado.' : 'Nenhum ambiente.'}</div>}</div>
    </>}

    {aba === 'revisoes' && <Revisoes p={p} />}
    {aba === 'historico' && rev && <Historico revisaoId={rev.id} versao={rev.versao_cena} />}
    {aba === 'arquivos' && <Arquivos p={p} aoMudar={setP} />}

    {modal === 'cadastro' && <CadastroProjeto projeto={p} aoFechar={() => setModal(null)} aoSalvar={setP} />}
    {modal === 'ambiente' && <NovoAmbiente aoFechar={() => setModal(null)} aoCriar={d => { setModal(null); comando('ambiente.criar', d, `${d.nome} criado`) }} />}
    {modal === 'importar' && <ImportarAmbiente aoFechar={() => setModal(null)} aoEscolher={id2 => { setModal(null); comando('ambiente.importar', { ambiente_id: id2 }, 'Ambiente trazido para o projeto') }} />}
    {modal && typeof modal === 'object' && 'renomear' in modal && <Motivo titulo={`Renomear ${modal.renomear.nome}`} rotulo="Novo nome" inicial={modal.renomear.nome} minimo={3}
      aoFechar={() => setModal(null)} aoConfirmar={nome => { const a = modal.renomear; setModal(null); comando('ambiente.renomear', { ambiente_id: a.id, nome }) }} />}
    {modal === 'devolver' && <Motivo titulo={`Devolver a revisão ${rev.sequencia}`} rotulo="O que precisa ser ajustado" aoFechar={() => setModal(null)}
      aoConfirmar={motivo => { setModal(null); executar(() => api(`${S}/revisoes/${rev.id}/decidir`, { body: { decisao: 'DEVOLVER', motivo, hash_conteudo: rev.hash_conteudo } }), 'Revisão devolvida: uma nova revisão em rascunho foi aberta') }} />}
    {modal === 'mudanca' && <Motivo titulo="Pedir mudança" rotulo="O que muda nesta nova revisão" aoFechar={() => setModal(null)}
      aoConfirmar={motivo => { setModal(null); executar(() => api(`${S}/projetos/${p.id}/revisoes`, { body: { motivo } }), 'Nova revisão aberta a partir da aprovada') }} />}
    {modal === 'arquivar' && <Motivo titulo={`Arquivar ${p.codigo}`} rotulo="Motivo do arquivamento" aoFechar={() => setModal(null)}
      aoConfirmar={motivo => { setModal(null); executar(() => api(`${S}/projetos/${p.id}/arquivar`, { body: { motivo } }), 'Projeto arquivado') }} />}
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

function NovoAmbiente({ aoFechar, aoCriar }: { aoFechar: () => void; aoCriar: (d: any) => void }) {
  const [d, setD] = useState({ nome: '', tipo: 'SALA', largura: '4,00', profundidade: '3,00', pe_direito: '2,70' })
  const n = (s: string) => Number(s.replace(',', '.'))
  const ok = d.nome.trim().length >= 3 && n(d.largura) >= 1 && n(d.largura) <= 50 && n(d.profundidade) >= 1 && n(d.profundidade) <= 50 && n(d.pe_direito) >= 2 && n(d.pe_direito) <= 8
  return <Modal titulo="Novo ambiente" onFechar={aoFechar} estreito>
    <p className="muted">Começa retangular com uma porta; o desenho fino e a calibração com trena são feitos no editor 3D.</p>
    <div className="form">
      <label className="span4">Nome<input value={d.nome} maxLength={120} onChange={e => setD({ ...d, nome: e.target.value })} placeholder="Ex.: Living" autoFocus /></label>
      <label className="span4">Tipo<select value={d.tipo} onChange={e => setD({ ...d, tipo: e.target.value })}>{TIPOS.map(t => <option key={t}>{t}</option>)}</select></label>
      <label className="span1">Largura (m)<input inputMode="decimal" value={d.largura} onChange={e => setD({ ...d, largura: e.target.value })} /></label>
      <label className="span1">Profundidade (m)<input inputMode="decimal" value={d.profundidade} onChange={e => setD({ ...d, profundidade: e.target.value })} /></label>
      <label className="span2">Pé-direito (m)<input inputMode="decimal" value={d.pe_direito} onChange={e => setD({ ...d, pe_direito: e.target.value })} /></label>
    </div>
    {!ok && <p className="muted">Lados de 1 a 50 m e pé-direito de 2 a 8 m.</p>}
    <div className="botoes"><button onClick={aoFechar}>Cancelar</button>
      <button className="primario" disabled={!ok} onClick={() => aoCriar({ nome: d.nome.trim(), tipo: d.tipo, largura: n(d.largura), profundidade: n(d.profundidade), pe_direito: n(d.pe_direito) })}>Criar</button></div>
  </Modal>
}

function ImportarAmbiente({ aoFechar, aoEscolher }: { aoFechar: () => void; aoEscolher: (id: number) => void }) {
  const [lista, setLista] = useState<any[] | null>(null)
  useEffect(() => { api<any[]>(`${S}/ambientes-avulsos`).then(setLista).catch(() => setLista([])) }, [])
  return <Modal titulo="Trazer ambiente existente" onFechar={aoFechar} estreito>
    <p className="muted">Ambientes desenhados no editor que ainda não pertencem a nenhum projeto.</p>
    {lista === null ? <p className="muted">Carregando…</p> : <div className="tabela"><table><tbody>
      {lista.map(a => <tr key={a.id}><td>{a.nome}{a.ficticio && <span className="muted"> · fictício</span>}</td><td>{a.tipo}</td>
        <td><button className="pequeno" onClick={() => aoEscolher(a.id)}>Trazer</button></td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhum ambiente avulso.</div>}</div>}
    <div className="botoes"><button onClick={aoFechar}>Fechar</button></div>
  </Modal>
}

function Revisoes({ p }: { p: any }) {
  const [de, setDe] = useState<number | ''>(p.revisoes[1]?.id ?? '')
  const [para, setPara] = useState<number | ''>(p.revisoes[0]?.id ?? '')
  const [cmp, setCmp] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    setCmp(null)
    if (de && para && de !== para) api(`${S}/revisoes/${de}/comparar/${para}`).then(setCmp).catch(e => setErro(e.message))
  }, [de, para])
  return <>
    <div className="tabela"><table><thead><tr><th>Revisão</th><th>Situação</th><th>Motivo</th><th>Enviada</th><th>Decisão</th></tr></thead><tbody>
      {p.revisoes.map((r: any) => <tr key={r.id}><td>{r.sequencia}</td><td><Revisao status={r.status} /></td><td>{r.motivo ?? ''}</td>
        <td>{r.enviada_em ? `${dataBR(r.enviada_em)} · ${r.enviada_por}` : ''}</td>
        <td>{r.decidida_em ? `${dataBR(r.decidida_em)} · ${r.decidida_por}${r.motivo_decisao ? ` · ${r.motivo_decisao}` : ''}` : ''}</td></tr>)}
    </tbody></table></div>
    {p.revisoes.length > 1 && <>
      <h3>Comparar revisões</h3>
      <div className="filtros">
        <label>De<select value={de} onChange={e => setDe(e.target.value ? +e.target.value : '')}>{p.revisoes.map((r: any) => <option key={r.id} value={r.id}>Revisão {r.sequencia}</option>)}</select></label>
        <label>Para<select value={para} onChange={e => setPara(e.target.value ? +e.target.value : '')}>{p.revisoes.map((r: any) => <option key={r.id} value={r.id}>Revisão {r.sequencia}</option>)}</select></label>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {cmp && <div className="tabela"><table><thead><tr><th>Ambiente</th><th>Situação</th><th>O que mudou</th><th>Antes</th><th>Depois</th></tr></thead><tbody>
        {cmp.ambientes.flatMap((a: any) => a.mudancas.length
          ? a.mudancas.map((m: any, i: number) => <tr key={`${a.ambiente}-${i}`}><td>{i === 0 ? a.ambiente : ''}</td><td>{i === 0 ? a.situacao.toLowerCase() : ''}</td>
            <td>{m.campo}{m.detalhe && <span className="muted"> · {m.detalhe}</span>}</td><td>{String(m.antes ?? '')}</td><td>{String(m.depois ?? '')}</td></tr>)
          : [<tr key={a.ambiente}><td>{a.ambiente}</td><td>{a.situacao.toLowerCase()}</td><td colSpan={3} className="muted">{a.situacao === 'IGUAL' ? 'sem mudanças' : ''}</td></tr>])}
      </tbody></table>{!cmp.ambientes.length && <div className="vazio">Nenhum ambiente nas duas revisões.</div>}</div>}
    </>}
  </>
}

function Historico({ revisaoId, versao }: { revisaoId: number; versao: number }) {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api<any[]>(`${S}/revisoes/${revisaoId}/comandos`).then(setLista).catch(() => setLista([])) }, [revisaoId, versao])
  return <div className="tabela"><table><thead><tr><th className="num">Versão</th><th>Alteração</th><th>Detalhe</th><th>Quem</th><th>Quando</th></tr></thead><tbody>
    {lista.map(c => <tr key={c.id}><td className="num">{c.versao_resultado}</td><td>{COMANDOS[c.tipo] ?? c.tipo}{c.desfaz && <span className="muted"> (desfazendo)</span>}{c.desfeito && <span className="muted"> · desfeito</span>}</td>
      <td>{c.dados.nome ?? c.dados.descricao ?? ''}</td><td>{c.autor}</td><td>{dataBR(c.em)}</td></tr>)}
  </tbody></table>{!lista.length && <div className="vazio">Nenhuma alteração nesta revisão ainda.</div>}</div>
}

function Arquivos({ p, aoMudar }: { p: any; aoMudar: (p: any) => void }) {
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
    {p.status !== 'ARQUIVADO' && <div className="filtros">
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
          <button className="pequeno perigo" onClick={() => setRemover(f)}>Remover</button></>}</td></tr>)}
    </tbody></table>{!p.arquivos.length && <div className="vazio">Nenhum arquivo. Envie fotos do local, plantas, medições e contratos.</div>}</div>
    {remover && <Motivo titulo={`Remover ${remover.nome}`} rotulo="Motivo da remoção" aoFechar={() => setRemover(null)}
      aoConfirmar={motivo => { const f = remover; setRemover(null); api(`${S}/arquivos/${f.id}/remover`, { body: { motivo } }).then(aoMudar).catch(e => setErro(e.message)) }} />}
  </>
}
