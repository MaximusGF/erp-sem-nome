// claude-2 — Engenharia de Sistemas (04/12/2026): portfólio, projeto (quadro com WIP e gates, backlog equilibrado,
// sprints com burndown e cerimônias, requisitos e testes com rastreabilidade, mudanças, equipe), revisões de código,
// releases, painel técnico, painel gerencial e configuração do setor.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { confirmar, pedirTexto } from '../components/Dialogo'
import {
  Anexos, B, CERIMONIAS, Conversa, CRITICIDADE, ETAPAS_DEV, Historico, Kpi, MODULOS_ERP, PAPEIS_PROJETO, PONTOS, PRIORIDADE,
  Prioridade, SITUACAO, Situacao, TIPOS_ITEM, URGENCIA, dec, idOuNulo, pct, quando, textoOuNulo, useAcao, usePessoas,
} from './ti_comum'

const SEM_GATES = ['ESTUDO', 'SUBTAREFA']
const METODOS: Record<string, string> = { SCRUM: 'Scrum (sprints)', KANBAN: 'Kanban (fluxo contínuo)', HIBRIDO: 'Híbrido' }
const CATEGORIAS_PRJ: Record<string, string> = { PROJETO: 'Projeto', INICIATIVA: 'Iniciativa', SUSTENTACAO: 'Sustentação' }
const SITUACOES_PRODUTO: Record<string, string> = { EM_CONSTRUCAO: 'Em construção', ATIVO: 'Ativo', DESCONTINUADO: 'Descontinuado' }
const TIPOS_REQ: Record<string, string> = { FUNCIONAL: 'Funcional', NAO_FUNCIONAL: 'Não funcional', REGRA_NEGOCIO: 'Regra de negócio',
  PERMISSAO: 'Permissão', SEGURANCA: 'Segurança' }
const TIPOS_CASO: Record<string, string> = { UNITARIO: 'Unitário', INTEGRACAO: 'Integração', REGRESSAO: 'Regressão', SEGURANCA: 'Segurança',
  ACEITE: 'Aceite', DESEMPENHO: 'Desempenho' }
const RESULTADO: Record<string, string> = { PASSOU: 'Passou', FALHOU: 'Falhou', BLOQUEADO: 'Bloqueado', SEM_EXECUCAO: 'Sem execução' }

const Resultado = ({ r }: { r?: string | null }) => <span className={`status ti-r-${r ?? 'SEM_EXECUCAO'}`}>{RESULTADO[r ?? 'SEM_EXECUCAO']}</span>

function SelPessoa({ valor, onMuda, rotulo, vazio = '—' }: { valor: any; onMuda: (v: string) => void; rotulo: string; vazio?: string }) {
  const pessoas = usePessoas()
  return <label>{rotulo}<select value={valor ?? ''} onChange={e => onMuda(e.target.value)}>
    <option value="">{vazio}</option>{pessoas.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
}

// ---- gráficos (SVG simples, sem biblioteca) ------------------------------------------------------------------------

/** Burndown: linha de referência (ideal, tracejada e neutra) e pontos que faltam (real), com dica ao passar o mouse. */
export function Burndown({ dados }: { dados: { dia: string; ideal: number; restante: number | null }[] }) {
  const [foco, setFoco] = useState<number | null>(null)
  if (!dados?.length) return <div className="vazio">Sem dados de burndown.</div>
  const L = 560, A = 200, m = { e: 36, d: 12, t: 12, b: 26 }
  const max = Math.max(1, ...dados.map(d => Math.max(d.ideal, d.restante ?? 0)))
  const x = (k: number) => m.e + (dados.length === 1 ? 0 : (k * (L - m.e - m.d)) / (dados.length - 1))
  const y = (v: number) => m.t + (A - m.t - m.b) * (1 - v / max)
  const linha = (f: (d: any) => number | null) => dados.map((d, k) => [k, f(d)] as const).filter(([, v]) => v != null)
    .map(([k, v], n) => `${n ? 'L' : 'M'}${x(k).toFixed(1)},${y(v as number).toFixed(1)}`).join(' ')
  const marcas = [...new Set([0, Math.round(max / 2), max])]  // com poucos pontos as marcas coincidem
  const passo = Math.max(1, Math.ceil(dados.length / 8))
  const atual = foco != null ? dados[foco] : null
  return <div className="ti-grafico">
    <div className="ti-legenda"><span><i className="ti-leg-ideal" /> Ideal</span><span><i className="ti-leg-real" /> Faltam (pontos)</span></div>
    <svg viewBox={`0 0 ${L} ${A}`} role="img" aria-label="Burndown da sprint" onMouseLeave={() => setFoco(null)}
      onMouseMove={e => {
        const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect()
        const px = ((e.clientX - r.left) / r.width) * L
        const k = Math.round(((px - m.e) / (L - m.e - m.d)) * (dados.length - 1))
        setFoco(Math.max(0, Math.min(dados.length - 1, k)))
      }}>
      {marcas.map(v => <g key={v}><line x1={m.e} x2={L - m.d} y1={y(v)} y2={y(v)} className="ti-grade" />
        <text x={m.e - 6} y={y(v) + 4} textAnchor="end" className="ti-eixo">{v}</text></g>)}
      {dados.map((d, k) => k % passo === 0 && <text key={k} x={x(k)} y={A - 8} textAnchor="middle" className="ti-eixo">{dataBR(d.dia).slice(0, 5)}</text>)}
      <path d={linha(d => d.ideal)} className="ti-linha-ideal" />
      <path d={linha(d => d.restante)} className="ti-linha-real" />
      {foco != null && <line x1={x(foco)} x2={x(foco)} y1={m.t} y2={A - m.b} className="ti-cruz" />}
      {foco != null && atual?.restante != null && <circle cx={x(foco)} cy={y(atual.restante)} r={4.5} className="ti-ponto" />}
    </svg>
    <div className="ti-dica" aria-live="polite">{atual ? `${dataBR(atual.dia)} · ideal ${dec(atual.ideal)} · faltam ${atual.restante ?? '—'}`
      : 'Passe o mouse no gráfico para ver cada dia.'}</div>
  </div>
}

/** Barras horizontais de uma série (contagens), com o valor ao lado. */
export function Barras({ linhas, rotulo }: { linhas: { nome: string; valor: number }[]; rotulo?: (n: string) => string }) {
  const max = Math.max(1, ...linhas.map(l => l.valor))
  if (!linhas.length) return <div className="vazio">Sem dados no período.</div>
  return <div className="barras">{linhas.map(l => <div key={l.nome} className="barra-linha" title={`${rotulo ? rotulo(l.nome) : l.nome}: ${l.valor}`}>
    <span className="barra-rotulo">{rotulo ? rotulo(l.nome) : l.nome}</span>
    <span className="barra"><i style={{ width: `${(100 * l.valor) / max}%` }} /></span><span className="barra-valor">{l.valor}</span></div>)}</div>
}

const MES_CURTO = (m: string) => ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'][Number(m.slice(5, 7)) - 1] + '/' + m.slice(2, 4)

// ---- portfólio --------------------------------------------------------------------------------------------------------

function FormProjeto({ onFechar, onSalvo }: { onFechar: () => void; onSalvo: (id: number) => void }) {
  const [produtos, setProdutos] = useState<any[]>([])
  const [f, setF] = useState<any>({ nome: '', objetivo: '', produto_id: '', categoria: 'PROJETO', metodo: 'SCRUM', modulo_erp: '', patrocinador_id: '',
    responsavel_id: '', po_id: '', scrum_master_id: '', tech_lead_id: '', inicio: hoje(), previsao_fim: '', orcamento_horas: '',
    exige_revisao_codigo: true, exige_testes: true })
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  useEffect(() => { api<any[]>(`${B}/produtos`).then(setProdutos).catch(() => undefined) }, [])
  const salvar = async () => {
    setErro('')
    const corpo: any = { ...f, modulo_erp: f.modulo_erp || null, inicio: f.inicio || null, previsao_fim: f.previsao_fim || null }
    for (const k of ['produto_id', 'patrocinador_id', 'responsavel_id', 'po_id', 'scrum_master_id', 'tech_lead_id', 'orcamento_horas']) corpo[k] = idOuNulo(f[k])
    try { const p = await api(`${B}/projetos`, { method: 'POST', body: corpo }); onSalvo(p.id) } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo="Novo projeto" onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label className="span2">Nome<input value={f.nome} onChange={e => set('nome', e.target.value)} maxLength={150} autoFocus /></label>
      <label className="span2">Objetivo<textarea rows={3} value={f.objetivo} onChange={e => set('objetivo', e.target.value)} /></label>
      <label>Categoria<select value={f.categoria} onChange={e => set('categoria', e.target.value)}>
        <option value="PROJETO">Projeto</option><option value="INICIATIVA">Iniciativa</option></select></label>
      <label>Método<select value={f.metodo} onChange={e => set('metodo', e.target.value)}>
        {Object.entries(METODOS).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label>Sistema<select value={f.produto_id} onChange={e => set('produto_id', e.target.value)}>
        <option value="">—</option>{produtos.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
      <label>Módulo do ERP<select value={f.modulo_erp} onChange={e => set('modulo_erp', e.target.value)}>
        <option value="">—</option>{Object.entries(MODULOS_ERP).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <SelPessoa rotulo="Patrocinador" valor={f.patrocinador_id} onMuda={v => set('patrocinador_id', v)} />
      <SelPessoa rotulo="Responsável" valor={f.responsavel_id} onMuda={v => set('responsavel_id', v)} />
      <SelPessoa rotulo="Product Owner" valor={f.po_id} onMuda={v => set('po_id', v)} />
      <SelPessoa rotulo="Scrum Master" valor={f.scrum_master_id} onMuda={v => set('scrum_master_id', v)} />
      <SelPessoa rotulo="Tech Lead" valor={f.tech_lead_id} onMuda={v => set('tech_lead_id', v)} />
      <label>Orçamento (horas)<input type="number" min={1} value={f.orcamento_horas} onChange={e => set('orcamento_horas', e.target.value)} /></label>
      <label>Início<input type="date" value={f.inicio} onChange={e => set('inicio', e.target.value)} /></label>
      <label>Previsão de fim<input type="date" value={f.previsao_fim} onChange={e => set('previsao_fim', e.target.value)} /></label>
      <label className="check"><input type="checkbox" checked={f.exige_revisao_codigo} onChange={e => set('exige_revisao_codigo', e.target.checked)} /> Exige revisão de código</label>
      <label className="check"><input type="checkbox" checked={f.exige_testes} onChange={e => set('exige_testes', e.target.checked)} /> Exige testes aprovados</label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button>
      <button className="primario" disabled={f.nome.trim().length < 3 || f.objetivo.trim().length < 10} onClick={salvar}>Criar projeto</button></div>
  </Modal>
}

function FormProduto({ produto, onFechar, onSalvo }: { produto?: any; onFechar: () => void; onSalvo: () => void }) {
  const [lig, setLig] = useState<any>({ itens_configuracao: [] })
  const [f, setF] = useState<any>(produto ?? { nome: '', descricao: '', dono_id: '', tech_lead_id: '', item_configuracao_id: '', repositorio_url: '',
    meta_produto: '', status: 'ATIVO' })
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  useEffect(() => { api(`${B}/ligacoes`).then(setLig).catch(() => undefined) }, [])
  const salvar = async () => {
    setErro('')
    const corpo = { nome: f.nome, descricao: textoOuNulo(f.descricao), dono_id: idOuNulo(f.dono_id), tech_lead_id: idOuNulo(f.tech_lead_id),
      item_configuracao_id: idOuNulo(f.item_configuracao_id), repositorio_url: textoOuNulo(f.repositorio_url), meta_produto: textoOuNulo(f.meta_produto),
      status: f.status }
    try { await api(produto ? `${B}/produtos/${produto.id}` : `${B}/produtos`, { method: produto ? 'PUT' : 'POST', body: corpo }); onSalvo() }
    catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={produto ? `Sistema ${produto.nome}` : 'Novo sistema'} onFechar={onFechar}>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label className="span2">Nome<input value={f.nome} onChange={e => set('nome', e.target.value)} maxLength={120} /></label>
      <label className="span2">Descrição<textarea rows={2} value={f.descricao ?? ''} onChange={e => set('descricao', e.target.value)} /></label>
      <label className="span2">Meta do produto<textarea rows={2} value={f.meta_produto ?? ''} onChange={e => set('meta_produto', e.target.value)} /></label>
      <SelPessoa rotulo="Dono (Product Owner)" valor={f.dono_id} onMuda={v => set('dono_id', v)} />
      <SelPessoa rotulo="Tech Lead" valor={f.tech_lead_id} onMuda={v => set('tech_lead_id', v)} />
      <label>Item do CMDB<select value={f.item_configuracao_id ?? ''} onChange={e => set('item_configuracao_id', e.target.value)}>
        <option value="">—</option>{lig.itens_configuracao.map((x: any) => <option key={x.id} value={x.id}>{x.codigo} — {x.nome}</option>)}</select></label>
      <label>Situação<select value={f.status} onChange={e => set('status', e.target.value)}>
        {Object.entries(SITUACOES_PRODUTO).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label className="span2">Repositório<input value={f.repositorio_url ?? ''} onChange={e => set('repositorio_url', e.target.value)} placeholder="https://github.com/…" /></label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" disabled={f.nome.trim().length < 2} onClick={salvar}>Salvar</button></div>
  </Modal>
}

export function PortfolioTI() {
  const { pode } = useAuth()
  const nav = useNavigate()
  const [aba, setAba] = useState<'projetos' | 'sistemas'>('projetos')
  const [projetos, setProjetos] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [ativos, setAtivos] = useState(true)
  const [novo, setNovo] = useState(false)
  const [produto, setProduto] = useState<any>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`${B}/projetos?ativos=${ativos}`).then(setProjetos).catch(e => setErro(e.message))
    api<any[]>(`${B}/produtos`).then(setProdutos).catch(() => undefined)
  }, [ativos])
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Portfólio</h1>
      {aba === 'projetos' && pode('TIP_PORTFOLIO', 'incluir') && <button className="primario" onClick={() => setNovo(true)}>Novo projeto</button>}
      {aba === 'sistemas' && pode('TIP_PORTFOLIO', 'incluir') && <button className="primario" onClick={() => setProduto({})}>Novo sistema</button>}</div>
    <p className="muted">Projetos e iniciativas aprovados na triagem, e os sistemas (produtos) que o setor mantém. A sustentação de cada
      empresa roda num quadro Kanban contínuo.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="abas"><button className={aba === 'projetos' ? 'ativa' : ''} onClick={() => setAba('projetos')}>Projetos</button>
      <button className={aba === 'sistemas' ? 'ativa' : ''} onClick={() => setAba('sistemas')}>Sistemas</button></div>
    {aba === 'projetos' && <>
      <div className="filtros"><label className="check"><input type="checkbox" checked={ativos} onChange={e => setAtivos(e.target.checked)} /> Só os ativos</label></div>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Nome</th><th>Categoria</th><th>Método</th><th>Situação</th><th>Responsável</th>
        <th className="num">Itens</th><th className="num">Progresso</th><th>Previsão</th><th className="num">Horas</th></tr></thead><tbody>
        {projetos.map(p => <tr key={p.id} className="clicavel" onClick={() => nav(`/ti/projetos/${p.id}`)}>
          <td>{p.codigo}</td><td>{p.nome}{p.produto && <div className="muted">{p.produto}</div>}</td><td>{CATEGORIAS_PRJ[p.categoria] ?? p.categoria}</td>
          <td>{METODOS[p.metodo]}</td><td><Situacao s={p.status} /></td><td>{p.responsavel ?? '—'}</td><td className="num">{p.itens}</td>
          <td className="num">{p.progresso}%</td><td className={p.atrasado ? 'vencido' : ''}>{dataBR(p.previsao_fim) || '—'}</td>
          <td className="num">{dec(p.horas_apontadas)}{p.orcamento_horas ? ` / ${p.orcamento_horas}` : ''}</td></tr>)}
      </tbody></table>{!projetos.length && <div className="vazio">Nenhum projeto.</div>}</div>
    </>}
    {aba === 'sistemas' && <div className="tabela"><table><thead><tr><th>Código</th><th>Sistema</th><th>Situação</th><th>Dono</th><th>Tech Lead</th>
      <th className="num">Projetos ativos</th><th className="num">Demandas abertas</th><th>Repositório</th></tr></thead><tbody>
      {produtos.map(p => <tr key={p.id} className={pode('TIP_PORTFOLIO', 'alterar') ? 'clicavel' : ''} onClick={() => pode('TIP_PORTFOLIO', 'alterar') && setProduto(p)}>
        <td>{p.codigo}</td><td>{p.nome}{p.meta_produto && <div className="muted">{p.meta_produto}</div>}</td><td>{SITUACOES_PRODUTO[p.status]}</td>
        <td>{p.dono ?? '—'}</td><td>{p.tech_lead ?? '—'}</td><td className="num">{p.projetos_ativos}</td><td className="num">{p.demandas_abertas}</td>
        <td>{p.repositorio_url ? <a href={p.repositorio_url} target="_blank" rel="noreferrer noopener" onClick={e => e.stopPropagation()}>abrir</a> : '—'}</td></tr>)}
    </tbody></table>{!produtos.length && <div className="vazio">Nenhum sistema cadastrado.</div>}</div>}
    {novo && <FormProjeto onFechar={() => setNovo(false)} onSalvo={id => nav(`/ti/projetos/${id}`)} />}
    {produto && <FormProduto produto={produto.id ? produto : undefined} onFechar={() => setProduto(null)} onSalvo={() => { setProduto(null); carregar() }} />}
  </>
}

// ---- item (gaveta) -----------------------------------------------------------------------------------------------------

function FormItem({ projeto, pai, onFechar, onSalvo }: { projeto: any; pai?: any; onFechar: () => void; onSalvo: (id: number) => void }) {
  const [f, setF] = useState<any>({ tipo: pai ? 'SUBTAREFA' : 'HISTORIA', titulo: '', descricao: '', criterios_aceite: '', prioridade: pai?.prioridade ?? 'MEDIO',
    esforco: '', estimativa_horas: '', responsavel_id: '', epico_id: pai?.epico_id ?? '', emergencial: false })
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  const salvar = async () => {
    setErro('')
    const corpo = { ...f, descricao: textoOuNulo(f.descricao), criterios_aceite: textoOuNulo(f.criterios_aceite), esforco: idOuNulo(f.esforco),
      estimativa_horas: f.estimativa_horas ? Number(f.estimativa_horas) : null, responsavel_id: idOuNulo(f.responsavel_id),
      epico_id: idOuNulo(f.epico_id), pai_id: pai?.id ?? null, demanda_id: pai?.demanda_id ?? null }
    try { const i = await api(`${B}/projetos/${projeto.id}/itens`, { method: 'POST', body: corpo }); onSalvo(i.id) } catch (e: any) { setErro(e.message) }
  }
  return <Modal titulo={pai ? `Subtarefa de #${pai.id}` : `Novo item em ${projeto.codigo}`} onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      {!pai && <label>Tipo<select value={f.tipo} onChange={e => set('tipo', e.target.value)}>
        {Object.entries(TIPOS_ITEM).filter(([k]) => k !== 'SUBTAREFA').map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>}
      <label>Prioridade<select value={f.prioridade} onChange={e => set('prioridade', e.target.value)}>
        {Object.entries(PRIORIDADE).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label className="span2">Título<input value={f.titulo} onChange={e => set('titulo', e.target.value)} maxLength={150} autoFocus /></label>
      <label className="span2">Descrição{f.tipo === 'HISTORIA' && <small className="muted"> — como [quem], quero [o quê], para [por quê]</small>}
        <textarea rows={3} value={f.descricao} onChange={e => set('descricao', e.target.value)} /></label>
      {f.tipo !== 'SUBTAREFA' && <label className="span2">Critérios de aceite<textarea rows={3} value={f.criterios_aceite} onChange={e => set('criterios_aceite', e.target.value)} /></label>}
      <label>Esforço (pontos)<select value={f.esforco} onChange={e => set('esforco', e.target.value)}>
        <option value="">Sem estimativa</option>{PONTOS.map(p => <option key={p} value={p}>{p}</option>)}</select></label>
      <label>Estimativa (horas)<input type="number" min={0.5} step={0.5} value={f.estimativa_horas} onChange={e => set('estimativa_horas', e.target.value)} /></label>
      <SelPessoa rotulo="Responsável" valor={f.responsavel_id} onMuda={v => set('responsavel_id', v)} />
      {!pai && projeto.epicos?.length > 0 && <label>Épico<select value={f.epico_id} onChange={e => set('epico_id', e.target.value)}>
        <option value="">—</option>{projeto.epicos.map((e: any) => <option key={e.id} value={e.id}>{e.titulo}</option>)}</select></label>}
      {!pai && <label className="check span2"><input type="checkbox" checked={f.emergencial} onChange={e => set('emergencial', e.target.checked)} />
        Emergencial (fura a fila e o limite de WIP; só para parada de operação, risco legal, financeiro ou de segurança)</label>}
    </div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" disabled={f.titulo.trim().length < 3} onClick={salvar}>Criar</button></div>
  </Modal>
}

function Publicar({ item, onFechar, onFeito }: { item: any; onFechar: () => void; onFeito: () => void }) {
  const [lig, setLig] = useState<any>({ releases: [], mudancas: [] })
  const [f, setF] = useState({ release_id: item.release_id ?? '', mudanca_id: item.mudanca_id ?? '' })
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${B}/ligacoes`).then(setLig).catch(() => undefined) }, [])
  return <Modal titulo={`Publicar #${item.id}`} onFechar={onFechar} estreito>
    {erro && <div className="erro">{erro}</div>}
    <p className="muted">Informe a release ou a mudança (aprovada e implantada na administração técnica) que levou o item para produção.</p>
    <div className="form">
      <label className="span2">Release<select value={f.release_id} onChange={e => setF({ ...f, release_id: e.target.value })}>
        <option value="">—</option>{lig.releases.map((x: any) => <option key={x.id} value={x.id}>{x.release} · {x.ambiente} · {x.status}</option>)}</select></label>
      <label className="span2">Mudança<select value={f.mudanca_id} onChange={e => setF({ ...f, mudanca_id: e.target.value })}>
        <option value="">—</option>{lig.mudancas.map((x: any) => <option key={x.id} value={x.id}>{x.numero} — {x.titulo} · {x.status}</option>)}</select></label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={async () => {
      setErro('')
      try { await api(`${B}/itens/${item.id}/publicar`, { method: 'POST', body: { release_id: idOuNulo(f.release_id), mudanca_id: idOuNulo(f.mudanca_id) } }); onFeito() }
      catch (e: any) { setErro(e.message) }
    }}>Publicar</button></div>
  </Modal>
}

/** Pede o que a transição exige e move o item; homologação e publicação usam ação própria. */
async function moverItem(item: any, para: string, executar: (fn: () => Promise<unknown>, ok?: string) => Promise<boolean>,
  abrirPublicar: (i: any) => void) {
  let comentario: string | null = null
  if (para === 'PUBLICADO' && !SEM_GATES.includes(item.tipo)) { abrirPublicar(item); return }
  if (item.status === 'EM_HOMOLOGACAO' && para === 'PRONTO_PARA_PUBLICAR') {
    if (!(await confirmar(`Aceitar a entrega "${item.titulo}"?`))) return
    return executar(() => api(`${B}/itens/${item.id}/homologar`, { method: 'POST', body: { aprovado: true } }), 'Entrega aceita.')
  }
  if (item.status === 'EM_HOMOLOGACAO' && para === 'EM_DESENVOLVIMENTO') {
    const parecer = await pedirTexto('O que falta? (volta para o desenvolvimento)')
    if (!parecer) return
    return executar(() => api(`${B}/itens/${item.id}/homologar`, { method: 'POST', body: { aprovado: false, parecer } }), 'Devolvido ao desenvolvimento.')
  }
  if (para === 'CANCELADO') { comentario = await pedirTexto('Motivo do cancelamento'); if (!comentario) return }
  else if (para === 'PUBLICADO') { comentario = await pedirTexto('Registre a conclusão (o que foi feito ou decidido)'); if (!comentario) return }
  else if (item.emergencial && item.status === 'EM_TESTES' && para === 'PRONTO_PARA_PUBLICAR') {
    comentario = await pedirTexto('Emergencial sem homologação: justifique'); if (!comentario) return
  }
  return executar(() => api(`${B}/itens/${item.id}/mover`, { method: 'POST', body: { para, comentario } }))
}

function ItemGaveta({ id, projeto, onFechar, onMudou, onAbrir }: { id: number; projeto: any; onFechar: () => void; onMudou: () => void; onAbrir: (id: number) => void }) {
  const { pode } = useAuth()
  const [i, setI] = useState<any>(null)
  const [ed, setEd] = useState<any>(null)
  const [aba, setAba] = useState<'geral' | 'qualidade' | 'conversa' | 'historico'>('geral')
  const [publicar, setPublicar] = useState(false)
  const [sub, setSub] = useState(false)
  const [lig, setLig] = useState<any>(null)
  const [reqs, setReqs] = useState<any[]>([])
  const [horas, setHoras] = useState({ data: hoje(), horas: '1', descricao: '' })
  const [rev, setRev] = useState<any>(null)
  const carregar = useCallback(() => {
    api(`${B}/itens/${id}`).then(x => { setI(x); setEd(null) }).catch(e => setErro(e.message))
    onMudou()
  }, [id])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(() => { api(`${B}/itens/${id}`).then(setI).catch(e => setErro(e.message)) }, [id])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (aba === 'qualidade' && !lig) {
      api(`${B}/ligacoes`).then(setLig).catch(() => setLig({ suites: [] }))
      if (pode('TIP_QUALIDADE')) api<any[]>(`${B}/projetos/${projeto.id}/requisitos`).then(setReqs).catch(() => undefined)
    }
  }, [aba])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!i) return <Modal titulo="Item" onFechar={onFechar} gaveta largo protegido={false}><Mensagens /><div className="carregando">Carregando…</div></Modal>
  const alterar = pode('TIP_BACKLOG', 'alterar')
  const fechado = ['PUBLICADO', 'CANCELADO'].includes(i.status)
  const put = (body: any, ok = 'Item salvo.') => executar(() => api(`${B}/itens/${i.id}`, { method: 'PUT', body }), ok)
  const marcarDod = (k: number, v: boolean) => {
    const feitos = i.definicao_pronto.filter((d: any) => d.feito).map((d: any) => d.indice).filter((x: number) => x !== k)
    // marca na hora (a caixa não fica parada esperando o servidor); se o servidor recusar, o recarregamento desfaz
    setI((x: any) => ({ ...x, definicao_pronto: x.definicao_pronto.map((d: any) => d.indice === k ? { ...d, feito: v } : d) }))
    put({ pronto_confirmado: v ? [...feitos, k] : feitos }, '').then(ok => { if (!ok) carregar() })
  }
  const proximos: Record<string, string[]> = {
    BACKLOG: ['PRONTO_PARA_FAZER'], PRONTO_PARA_FAZER: ['EM_DESENVOLVIMENTO', 'BACKLOG'],
    EM_DESENVOLVIMENTO: SEM_GATES.includes(i.tipo) ? ['PUBLICADO', 'PRONTO_PARA_FAZER']
      : [projeto.exige_revisao_codigo ? 'EM_REVISAO' : projeto.exige_testes ? 'EM_TESTES' : 'EM_HOMOLOGACAO', 'PRONTO_PARA_FAZER'],
    EM_REVISAO: [projeto.exige_testes ? 'EM_TESTES' : 'EM_HOMOLOGACAO', 'EM_DESENVOLVIMENTO'],
    EM_TESTES: i.emergencial ? ['EM_HOMOLOGACAO', 'PRONTO_PARA_PUBLICAR', 'EM_DESENVOLVIMENTO'] : ['EM_HOMOLOGACAO', 'EM_DESENVOLVIMENTO'],
    EM_HOMOLOGACAO: [], PRONTO_PARA_PUBLICAR: ['PUBLICADO'],
  }
  const rotulo = (s: string) => projeto.colunas?.find((c: any) => c.status === s)?.rotulo ?? SITUACAO[s] ?? s
  return <Modal titulo={`#${i.id} — ${i.titulo}`} onFechar={onFechar} gaveta largo protegido={!!ed}>
    <Mensagens />
    <p><Situacao s={i.status} /> · {TIPOS_ITEM[i.tipo]} · <Prioridade p={i.prioridade} />{i.emergencial && <b className="vencido"> · emergencial</b>}
      {i.bloqueado && <b className="vencido"> · bloqueado: {i.motivo_bloqueio}</b>}
      {i.demanda && <> · demanda <Link to={`/ti/demandas/${i.demanda.id}`}>{i.demanda.numero}</Link></>}</p>
    {alterar && !fechado && <div className="botoes">
      {(proximos[i.status] ?? []).map(s => <button key={s} className={s === (proximos[i.status] ?? [])[0] ? 'primario' : ''}
        onClick={() => moverItem(i, s, executar, () => setPublicar(true))}>→ {rotulo(s)}</button>)}
      <button onClick={async () => {
        if (i.bloqueado) return executar(() => api(`${B}/itens/${i.id}/bloquear`, { method: 'POST', body: { bloqueado: false } }), 'Desbloqueado.')
        const motivo = await pedirTexto('O que está impedindo?')
        if (motivo) executar(() => api(`${B}/itens/${i.id}/bloquear`, { method: 'POST', body: { bloqueado: true, motivo } }), 'Impedimento registrado.')
      }}>{i.bloqueado ? 'Desbloquear' : 'Registrar impedimento'}</button>
      {i.tipo !== 'SUBTAREFA' && <button onClick={() => setSub(true)}>Nova subtarefa</button>}
      <button onClick={() => moverItem(i, 'CANCELADO', executar, () => undefined)}>Cancelar item</button>
    </div>}
    {i.status === 'EM_HOMOLOGACAO' && <p className="muted">Aguardando homologação de quem pediu{i.quem_homologa ? '' : ' (ou de quem tem permissão de aceitar)'}.</p>}
    <div className="abas">{(['geral', 'qualidade', 'conversa', 'historico'] as const).map(a =>
      <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>{{ geral: 'Geral', qualidade: 'Qualidade e testes', conversa: 'Comentários e anexos', historico: 'Histórico' }[a]}</button>)}</div>
    {aba === 'geral' && <>
      {ed ? <div className="form">
        <label className="span2">Título<input value={ed.titulo} onChange={e => setEd({ ...ed, titulo: e.target.value })} /></label>
        <label className="span2">Descrição<textarea rows={4} value={ed.descricao ?? ''} onChange={e => setEd({ ...ed, descricao: e.target.value })} /></label>
        <label className="span2">Critérios de aceite<textarea rows={3} value={ed.criterios_aceite ?? ''} onChange={e => setEd({ ...ed, criterios_aceite: e.target.value })} /></label>
        <label>Prioridade<select value={ed.prioridade} onChange={e => setEd({ ...ed, prioridade: e.target.value })}>
          {Object.entries(PRIORIDADE).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
        <label>Esforço (pontos)<select value={ed.esforco ?? ''} onChange={e => setEd({ ...ed, esforco: e.target.value })}>
          <option value="">Sem estimativa</option>{PONTOS.map(p => <option key={p} value={p}>{p}</option>)}</select></label>
        <label>Estimativa (horas)<input type="number" min={0.5} step={0.5} value={ed.estimativa_horas ?? ''} onChange={e => setEd({ ...ed, estimativa_horas: e.target.value })} /></label>
        <SelPessoa rotulo="Responsável" valor={ed.responsavel_id} onMuda={v => setEd({ ...ed, responsavel_id: v })} />
        {projeto.epicos?.length > 0 && <label>Épico<select value={ed.epico_id ?? ''} onChange={e => setEd({ ...ed, epico_id: e.target.value })}>
          <option value="">—</option>{projeto.epicos.map((e: any) => <option key={e.id} value={e.id}>{e.titulo}</option>)}</select></label>}
        {projeto.iteracoes?.length > 0 && <label>Sprint<select value={ed.iteracao_id ?? ''} onChange={e => setEd({ ...ed, iteracao_id: e.target.value })}>
          <option value="">Fora de sprint</option>{projeto.iteracoes.filter((s: any) => s.status !== 'ENCERRADA').map((s: any) =>
            <option key={s.id} value={s.id}>{s.nome}</option>)}</select></label>}
        <div className="botoes span2"><button onClick={() => setEd(null)}>Descartar</button><button className="primario" onClick={() => put({
          titulo: ed.titulo, descricao: textoOuNulo(ed.descricao), criterios_aceite: textoOuNulo(ed.criterios_aceite), prioridade: ed.prioridade,
          esforco: idOuNulo(ed.esforco), estimativa_horas: ed.estimativa_horas ? Number(ed.estimativa_horas) : null,
          responsavel_id: idOuNulo(ed.responsavel_id), epico_id: idOuNulo(ed.epico_id), iteracao_id: idOuNulo(ed.iteracao_id) })}>Salvar</button></div>
      </div> : <>
        <div className="grade-dados">
          <div><div className="rotulo">Responsável</div><div>{i.responsavel ?? '—'}</div></div>
          <div><div className="rotulo">Esforço</div><div>{i.esforco ? `${i.esforco} pt` : 'sem estimativa'}{i.estimativa_horas ? ` · ${dec(i.estimativa_horas)} h previstas` : ''}</div></div>
          <div><div className="rotulo">Horas apontadas</div><div>{dec(i.horas_apontadas)} h</div></div>
          <div><div className="rotulo">Etapa (PDF)</div><div>{alterar && !fechado ? <select value={i.etapa_dev ?? ''} onChange={e => put({ etapa_dev: e.target.value || null }, '')}>
            <option value="">—</option>{Object.entries(ETAPAS_DEV).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select> : ETAPAS_DEV[i.etapa_dev] ?? '—'}</div></div>
          {i.aceito_por && <div><div className="rotulo">Aceito por</div><div>{i.aceito_por} em {dataBR(i.aceito_em)}</div></div>}
          {i.homologacao_dispensada && <div><div className="rotulo">Homologação dispensada</div><div>{i.homologacao_dispensada}</div></div>}
        </div>
        {i.descricao && <><h3>Descrição</h3><p style={{ whiteSpace: 'pre-wrap' }}>{i.descricao}</p></>}
        <h3>Critérios de aceite</h3><p style={{ whiteSpace: 'pre-wrap' }}>{i.criterios_aceite || <span className="muted">Ainda não escritos (obrigatórios antes da homologação).</span>}</p>
        {alterar && !fechado && <div className="botoes"><button onClick={() => setEd({ ...i })}>Editar</button></div>}
      </>}
      {i.tipo !== 'SUBTAREFA' && <><h3>Definição de Pronto</h3>
        <ul className="ti-dod">{i.definicao_pronto.map((d: any) => <li key={d.indice}><label className="check">
          <input type="checkbox" checked={d.feito} disabled={!alterar || fechado} onChange={e => marcarDod(d.indice, e.target.checked)} /> {d.texto}</label></li>)}</ul></>}
      <h3>Dependências</h3>
      {!i.dependencias.length && !i.bloqueia.length && <div className="vazio">Nenhuma.</div>}
      <ul>{i.dependencias.map((d: any) => <li key={d.id}>Depende de <button className="link" onClick={() => onAbrir(d.item_id)}>#{d.item_id} {d.titulo}</button> <Situacao s={d.status} />
        {alterar && <button className="link" onClick={() => executar(() => api(`${B}/dependencias/${d.id}`, { method: 'DELETE' }))}> · remover</button>}</li>)}
        {i.bloqueia.map((d: any) => <li key={`b${d.item_id}`}>Segura <button className="link" onClick={() => onAbrir(d.item_id)}>#{d.item_id} {d.titulo}</button> <Situacao s={d.status} /></li>)}</ul>
      {alterar && !fechado && <div className="botoes"><button onClick={async () => {
        const n = await pedirTexto('Número do item de que este depende (#)')
        if (n && Number(n)) executar(() => api(`${B}/itens/${i.id}/dependencias`, { method: 'POST', body: { id: Number(n) } }), 'Dependência registrada.')
      }}>Adicionar dependência</button></div>}
      {i.subitens.length > 0 && <><h3>Subtarefas</h3><ul>{i.subitens.map((s: any) =>
        <li key={s.id}><button className="link" onClick={() => onAbrir(s.id)}>#{s.id} {s.titulo}</button> <Situacao s={s.status} /></li>)}</ul></>}
      {pode('TIP_BACKLOG', 'consultar') && !fechado && <><h3>Apontar horas</h3><div className="filtros">
        <label>Dia<input type="date" max={hoje()} value={horas.data} onChange={e => setHoras({ ...horas, data: e.target.value })} /></label>
        <label>Horas<input type="number" min={0.25} max={16} step={0.25} value={horas.horas} onChange={e => setHoras({ ...horas, horas: e.target.value })} /></label>
        <label>O que fez<input value={horas.descricao} maxLength={300} onChange={e => setHoras({ ...horas, descricao: e.target.value })} /></label>
        <button onClick={() => executar(() => api(`${B}/apontamentos`, { method: 'POST', body: { item_id: i.id, data: horas.data, horas: Number(horas.horas),
          atividade: 'DESENVOLVIMENTO', descricao: textoOuNulo(horas.descricao) } }), 'Horas apontadas.')}>Apontar</button></div></>}
    </>}
    {aba === 'qualidade' && <>
      <h3>Revisões de código</h3>
      {!i.revisoes.length && <div className="vazio">Nenhuma revisão pedida.</div>}
      {i.revisoes.length > 0 && <div className="tabela"><table><thead><tr><th>Pedida</th><th>Autor</th><th>Revisor</th><th>PR / branch</th><th>Situação</th><th>Parecer</th></tr></thead><tbody>
        {i.revisoes.map((r: any) => <tr key={r.id}><td>{quando(r.solicitada_em)}</td><td>{r.autor}</td><td>{r.revisor ?? 'qualquer revisor'}</td>
          <td>{r.pull_request ? <a href={r.pull_request} target="_blank" rel="noreferrer noopener">{r.branch || 'pull request'}</a> : r.branch || '—'}</td>
          <td><Situacao s={r.status} /></td><td>{r.parecer ?? ''}</td></tr>)}</tbody></table></div>}
      {alterar && !fechado && (rev ? <div className="form">
        <label>Repositório<input value={rev.repositorio} onChange={e => setRev({ ...rev, repositorio: e.target.value })} /></label>
        <label>Branch<input value={rev.branch} onChange={e => setRev({ ...rev, branch: e.target.value })} /></label>
        <label>Pull request (link)<input value={rev.pull_request} onChange={e => setRev({ ...rev, pull_request: e.target.value })} /></label>
        <label>Commit<input value={rev.commit} onChange={e => setRev({ ...rev, commit: e.target.value })} /></label>
        <SelPessoa rotulo="Revisor" vazio="Qualquer revisor" valor={rev.revisor_id} onMuda={v => setRev({ ...rev, revisor_id: v })} />
        <div className="botoes span2"><button onClick={() => setRev(null)}>Cancelar</button><button className="primario" onClick={async () => {
          const ok = await executar(() => api(`${B}/itens/${i.id}/revisoes`, { method: 'POST', body: { repositorio: textoOuNulo(rev.repositorio),
            branch: textoOuNulo(rev.branch), pull_request: textoOuNulo(rev.pull_request), commit: textoOuNulo(rev.commit), revisor_id: idOuNulo(rev.revisor_id) } }),
            'Revisão pedida.')
          if (ok) setRev(null)
        }}>Pedir revisão</button></div></div>
        : <div className="botoes"><button onClick={() => setRev({ repositorio: '', branch: '', pull_request: '', commit: '', revisor_id: '' })}>Pedir revisão de código</button></div>)}
      <h3>Requisitos atendidos</h3>
      <ul>{i.requisitos.map((q: any) => <li key={q.id}>{q.codigo} — {q.titulo} <Situacao s={q.status} />
        {alterar && <button className="link" onClick={() => executar(() => api(`${B}/itens/${i.id}/requisitos/${q.id}`, { method: 'DELETE' }))}> · desligar</button>}</li>)}</ul>
      {!i.requisitos.length && <div className="vazio">Nenhum requisito ligado.</div>}
      {alterar && reqs.length > 0 && <div className="filtros"><label>Ligar requisito<select value="" onChange={e => e.target.value &&
        executar(() => api(`${B}/itens/${i.id}/requisitos`, { method: 'POST', body: { id: Number(e.target.value) } }), 'Requisito ligado.')}>
        <option value="">Escolha…</option>{reqs.filter(q => !i.requisitos.some((x: any) => x.id === q.id) && q.status !== 'DESCARTADO')
          .map(q => <option key={q.id} value={q.id}>{q.codigo} — {q.titulo}</option>)}</select></label></div>}
      <h3>Casos de teste</h3>
      {!i.casos.length && <div className="vazio">Nenhum caso de teste ligado (crie em Qualidade, no projeto).</div>}
      <ul>{i.casos.map((c: any) => <li key={c.id}>{c.codigo} — {c.titulo} ({TIPOS_CASO[c.tipo]}) <Resultado r={c.ultimo} />
        {pode('TIP_QUALIDADE', 'executar_testes') && !fechado && <> · <button className="link" onClick={() => executarCaso(c, i.id, executar)}>registrar execução</button></>}</li>)}</ul>
      {lig && alterar && !fechado && <div className="filtros"><label>Suíte de teste (administração técnica)<select value={i.suite_teste_id ?? ''}
        onChange={e => put({ suite_teste_id: idOuNulo(e.target.value) }, 'Suíte ligada.')}>
        <option value="">—</option>{lig.suites.map((s: any) => <option key={s.id} value={s.id}>{s.nome} · {s.status}</option>)}</select></label></div>}
    </>}
    {aba === 'conversa' && <>
      <Conversa lista={i.comentarios} podeInterno={false} onEnviar={async texto => {
        await executar(() => api(`${B}/itens/${i.id}/comentarios`, { method: 'POST', body: { texto } }))
      }} />
      <h3>Anexos</h3><Anexos entidade="ITEM" id={i.id} lista={i.anexos} podeEnviar={alterar} onMudou={carregar} />
    </>}
    {aba === 'historico' && <Historico h={i.historico} />}
    {publicar && <Publicar item={i} onFechar={() => setPublicar(false)} onFeito={() => { setPublicar(false); carregar() }} />}
    {sub && <FormItem projeto={projeto} pai={i} onFechar={() => setSub(false)} onSalvo={() => { setSub(false); carregar() }} />}
  </Modal>
}

async function executarCaso(c: any, itemId: number | null, executar: (fn: () => Promise<unknown>, ok?: string) => Promise<boolean>) {
  const r = (await pedirTexto(`Resultado de ${c.codigo}: digite PASSOU, FALHOU ou BLOQUEADO`, 'PASSOU'))?.trim().toUpperCase()
  if (!r) return
  if (!['PASSOU', 'FALHOU', 'BLOQUEADO'].includes(r)) { await confirmar('Use PASSOU, FALHOU ou BLOQUEADO.'); return }
  const observacao = r === 'PASSOU' ? null : await pedirTexto('O que aconteceu?')
  const abrir = r === 'FALHOU' && itemId ? await confirmar('Abrir um defeito para esta falha?') : false
  return executar(() => api(`${B}/casos/${c.id}/executar`, { method: 'POST', body: { resultado: r, item_id: itemId, observacao, abrir_defeito: abrir } }),
    'Execução registrada.')
}

// ---- projeto ---------------------------------------------------------------------------------------------------------

function Quadro({ projeto, onAbrir, versao }: { projeto: any; onAbrir: (id: number) => void; versao: number }) {
  const { pode } = useAuth()
  const [q, setQ] = useState<any>(null)
  const [sprint, setSprint] = useState<string>('')
  const [arrastando, setArrastando] = useState<any>(null)
  const [destino, setDestino] = useState('')
  const [publicar, setPublicar] = useState<any>(null)
  const carregar = useCallback(() => {
    api(`${B}/projetos/${projeto.id}/quadro${sprint ? `?iteracao_id=${sprint}` : ''}`).then(setQ).catch(e => setErro(e.message))
  }, [projeto.id, sprint])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar, versao])
  useEffect(() => {
    const ativa = projeto.iteracoes?.find((s: any) => s.status === 'EM_ANDAMENTO')
    if (ativa) setSprint(String(ativa.id))
  }, [projeto.id])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!q) return <Mensagens />
  const mover = pode('TIP_BACKLOG', 'alterar') && !['ENCERRADO', 'CANCELADO', 'SUSPENSO'].includes(projeto.status)
  const soltar = (para: string) => {
    const it = arrastando
    setArrastando(null); setDestino('')
    if (it && it.status !== para) moverItem(it, para, executar, setPublicar)
  }
  return <>
    <Mensagens />
    <div className="filtros">
      {projeto.iteracoes?.length > 0 && <label>Sprint<select value={sprint} onChange={e => setSprint(e.target.value)}>
        <option value="">Todas</option>{projeto.iteracoes.map((s: any) => <option key={s.id} value={s.id}>{s.nome} · {SITUACAO[s.status] ?? s.status}</option>)}</select></label>}
      <span className="muted">Arraste os cartões. Revisão, testes, homologação e publicação têm regras (gates); emergenciais furam o limite de WIP.</span>
    </div>
    <div className="kanban">{q.colunas.filter((c: any) => !c.oculta).map((c: any) =>
      <div key={c.status} className={`kanban-coluna${destino === c.status ? ' destino' : ''}${c.acima_wip ? ' ti-wip-estourado' : ''}`}
        onDragOver={e => { if (arrastando) { e.preventDefault(); setDestino(c.status) } }} onDragLeave={() => setDestino('')} onDrop={() => soltar(c.status)}>
        <div className="kanban-titulo">{c.rotulo} <span className={c.acima_wip ? 'vencido' : 'muted'}>{c.quantidade}{c.wip ? ` / ${c.wip}` : ''}</span></div>
        {c.itens.map((i: any) => <div key={i.id} draggable={mover} onDragStart={() => setArrastando(i)} onDragEnd={() => { setArrastando(null); setDestino('') }}
          onClick={() => onAbrir(i.id)} onKeyDown={e => e.key === 'Enter' && onAbrir(i.id)} tabIndex={0} role="button"
          className={`clicavel kanban-cartao ti-cartao${i.bloqueado ? ' ti-bloqueado' : ''}${i.emergencial ? ' ti-emergencial' : ''}`}>
          <div className="ti-cartao-topo"><span className="muted">#{i.id} · {TIPOS_ITEM[i.tipo]}</span><Prioridade p={i.prioridade} /></div>
          <div>{i.titulo}</div>
          <div className="muted ti-cartao-pe">{i.responsavel ?? 'sem responsável'}{i.esforco ? ` · ${i.esforco} pt` : ''}{i.demanda ? ` · ${i.demanda}` : ''}
            {i.emergencial && <b className="vencido"> · emergencial</b>}{i.bloqueado && <b className="vencido"> · bloqueado</b>}
            {i.dependencias_pendentes > 0 && <span> · aguarda {i.dependencias_pendentes} item(ns)</span>}
            {i.etapa_dev && <span> · {ETAPAS_DEV[i.etapa_dev]}</span>}</div>
        </div>)}
        {!c.itens.length && <div className="muted ti-vazio-coluna">—</div>}
      </div>)}</div>
    {publicar && <Publicar item={publicar} onFechar={() => setPublicar(null)} onFeito={() => { setPublicar(null); carregar() }} />}
  </>
}

function FilaEquilibrada({ projetoId, onAbrir }: { projetoId?: number; onAbrir?: (id: number, projetoId: number) => void }) {
  const [f, setF] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${B}/fila-equilibrada${projetoId ? `?projeto_id=${projetoId}` : ''}`).then(setF).catch(e => setErro(e.message)) }, [projetoId])
  if (erro) return <div className="erro">{erro}</div>
  if (!f) return null
  return <>
    <p className="muted">Ordem de atendimento pela política de capacidade: proporção {f.ciclo.map((n: string) => PRIORIDADE[n]).join(' · ')} por ciclo,
      emergenciais primeiro e envelhecimento (a cada {f.envelhecimento_dias} dias de espera o item sobe um nível, para nada ficar esquecido).</p>
    <div className="tabela"><table><thead><tr><th className="num">#</th><th>Item</th>{!projetoId && <th>Projeto</th>}<th>Tipo</th><th>Prioridade</th>
      <th>Nível na fila</th><th className="num">Pontos</th><th className="num">Espera</th><th>Por quê</th></tr></thead><tbody>
      {f.itens.map((x: any) => <tr key={x.item_id} className={onAbrir ? 'clicavel' : ''} onClick={() => onAbrir?.(x.item_id, x.projeto_id)}>
        <td className="num">{x.posicao}</td><td>{x.titulo}{x.demanda && <div className="muted">{x.demanda}</div>}{x.bloqueado && <span className="vencido"> · bloqueado</span>}</td>
        {!projetoId && <td><Link to={`/ti/projetos/${x.projeto_id}`} onClick={e => e.stopPropagation()}>{x.projeto}</Link></td>}
        <td>{TIPOS_ITEM[x.tipo]}</td><td><Prioridade p={x.nivel_original} /></td><td><Prioridade p={x.nivel_efetivo} /></td>
        <td className="num">{x.esforco ?? '—'}</td><td className="num">{x.espera_dias} d</td><td className="muted">{x.motivo}</td></tr>)}
    </tbody></table>{!f.itens.length && <div className="vazio">Backlog vazio.</div>}</div>
  </>
}

export function FilaTI() {
  const nav = useNavigate()
  return <><div className="topo"><h1>Fila equilibrada</h1></div>
    <FilaEquilibrada onAbrir={(id, prj) => nav(`/ti/projetos/${prj}?item=${id}`)} /></>
}

function NovaSprint({ projeto, onFechar, onSalvo }: { projeto: any; onFechar: () => void; onSalvo: (id: number) => void }) {
  const [f, setF] = useState<any>({ nome: `Sprint ${(projeto.iteracoes?.length ?? 0) + 1}`, objetivo: '', inicio: hoje(), fim: hoje(14), capacidade_pontos: '', capacidade_horas: '' })
  const [erro, setErro] = useState('')
  return <Modal titulo="Nova sprint" onFechar={onFechar}>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label>Nome<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} /></label>
      <label>Capacidade (pontos)<input type="number" min={1} value={f.capacidade_pontos} placeholder={projeto.velocidade ? `velocidade média ${projeto.velocidade}` : ''}
        onChange={e => setF({ ...f, capacidade_pontos: e.target.value })} /></label>
      <label className="span2">Meta da Sprint<input value={f.objetivo} maxLength={300} onChange={e => setF({ ...f, objetivo: e.target.value })}
        placeholder="O que esta sprint entrega de valor (obrigatória para iniciar)" /></label>
      <label>Início<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
      <label>Fim (até 1 mês)<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label>
      <label>Capacidade (horas)<input type="number" min={1} value={f.capacidade_horas} onChange={e => setF({ ...f, capacidade_horas: e.target.value })} /></label>
    </div>
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={async () => {
      setErro('')
      try {
        const s = await api(`${B}/projetos/${projeto.id}/iteracoes`, { method: 'POST', body: { ...f, objetivo: textoOuNulo(f.objetivo),
          capacidade_pontos: idOuNulo(f.capacidade_pontos), capacidade_horas: f.capacidade_horas ? Number(f.capacidade_horas) : null } })
        onSalvo(s.id)
      } catch (e: any) { setErro(e.message) }
    }}>Criar</button></div>
  </Modal>
}

function RegistrarCerimonia({ sprint, tipoInicial, onFechar, onFeito }: { sprint: any; tipoInicial: string; onFechar: () => void; onFeito: () => void }) {
  const pessoas = usePessoas()
  const [f, setF] = useState<any>({ tipo: tipoInicial, data: hoje(), duracao_min: tipoInicial === 'DAILY' ? 15 : 60, participantes: '', notas: '', impedimentos: '',
    meta: sprint?.objetivo ?? '', feedbacks: '', acoes: [] as any[] })
  const [erro, setErro] = useState('')
  const set = (k: string, v: any) => setF((x: any) => ({ ...x, [k]: v }))
  const limite = sprint.timebox?.[f.tipo]
  const tipos = ['PLANEJAMENTO', 'DAILY', 'REVISAO', 'RETROSPECTIVA']
  return <Modal titulo="Registrar cerimônia" onFechar={onFechar} largo>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label>Cerimônia<select value={f.tipo} onChange={e => set('tipo', e.target.value)}>{tipos.map(t => <option key={t} value={t}>{CERIMONIAS[t]}</option>)}</select></label>
      <label>Data<input type="date" value={f.data} onChange={e => set('data', e.target.value)} /></label>
      <label>Duração (min){limite && <small className="muted"> — timebox {limite} min</small>}<input type="number" min={1} value={f.duracao_min} onChange={e => set('duracao_min', Number(e.target.value))} /></label>
      <label>Participantes<input value={f.participantes} onChange={e => set('participantes', e.target.value)} /></label>
      {f.tipo === 'PLANEJAMENTO' && <label className="span2">Meta da Sprint<input value={f.meta} maxLength={300} onChange={e => set('meta', e.target.value)} /></label>}
      <label className="span2">{f.tipo === 'DAILY' ? 'O que fiz, o que farei' : f.tipo === 'REVISAO' ? 'O que foi apresentado e decidido' : 'Notas'}
        <textarea rows={3} value={f.notas} onChange={e => set('notas', e.target.value)} /></label>
      {f.tipo === 'DAILY' && <label className="span2">Impedimentos<textarea rows={2} value={f.impedimentos} onChange={e => set('impedimentos', e.target.value)} /></label>}
      {f.tipo === 'REVISAO' && <label className="span2">Feedbacks (um por linha)<textarea rows={3} value={f.feedbacks} onChange={e => set('feedbacks', e.target.value)} /></label>}
    </div>
    {['RETROSPECTIVA', 'REVISAO'].includes(f.tipo) && <><h3>Ações de melhoria</h3>
      {f.acoes.map((a: any, k: number) => <div key={k} className="form">
        <label className="span2">Ação<input value={a.descricao} onChange={e => set('acoes', f.acoes.map((x: any, j: number) => j === k ? { ...x, descricao: e.target.value } : x))} /></label>
        <label>Responsável<select value={a.responsavel_id} onChange={e => set('acoes', f.acoes.map((x: any, j: number) => j === k ? { ...x, responsavel_id: e.target.value } : x))}>
          <option value="">—</option>{pessoas.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label>Prazo<input type="date" value={a.prazo} onChange={e => set('acoes', f.acoes.map((x: any, j: number) => j === k ? { ...x, prazo: e.target.value } : x))} /></label>
      </div>)}
      <div className="botoes"><button onClick={() => set('acoes', [...f.acoes, { descricao: '', responsavel_id: '', prazo: '' }])}>Adicionar ação</button></div></>}
    <div className="botoes"><button onClick={onFechar}>Cancelar</button><button className="primario" onClick={async () => {
      setErro('')
      try {
        await api(`${B}/cerimonias`, { method: 'POST', body: { tipo: f.tipo, iteracao_id: sprint.id, projeto_id: sprint.projeto?.id ?? null,
          data: f.data, duracao_min: f.duracao_min, participantes: textoOuNulo(f.participantes), notas: textoOuNulo(f.notas),
          impedimentos: textoOuNulo(f.impedimentos), meta: f.tipo === 'PLANEJAMENTO' ? textoOuNulo(f.meta) : null,
          feedbacks: String(f.feedbacks).split('\n').map((x: string) => x.trim()).filter(Boolean),
          acoes: f.acoes.filter((a: any) => a.descricao.trim().length >= 3).map((a: any) => ({ descricao: a.descricao.trim(),
            responsavel_id: idOuNulo(a.responsavel_id), prazo: a.prazo || null })) } })
        onFeito()
      } catch (e: any) { setErro(e.message) }
    }}>Registrar</button></div>
  </Modal>
}

function SprintDetalhe({ id, onFechar, onMudou, onAbrirItem }: { id: number; onFechar: () => void; onMudou: () => void; onAbrirItem?: (id: number) => void }) {
  const { pode } = useAuth()
  const [s, setS] = useState<any>(null)
  const [sug, setSug] = useState<any>(null)
  const [cer, setCer] = useState('')
  const [meta, setMeta] = useState<string | null>(null)
  const carregar = useCallback(() => { api(`${B}/iteracoes/${id}`).then(setS).catch(e => setErro(e.message)); onMudou() }, [id])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(() => { api(`${B}/iteracoes/${id}`).then(setS).catch(e => setErro(e.message)) }, [id])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!s) return <Modal titulo="Sprint" onFechar={onFechar} gaveta largo protegido={false}><Mensagens /><div className="carregando">Carregando…</div></Modal>
  const editar = pode('TIP_SPRINTS', 'alterar') && s.status !== 'ENCERRADA'
  const itens = (adicionar: number[], remover: number[] = []) => executar(() => api(`${B}/iteracoes/${s.id}/itens`, { method: 'POST', body: { adicionar, remover } }))
  return <Modal titulo={`${s.nome} — ${s.projeto.codigo}`} onFechar={onFechar} gaveta largo protegido={false}>
    <Mensagens />
    <p><Situacao s={s.status} /> · {dataBR(s.inicio)} a {dataBR(s.fim)}{s.meta_atingida != null && ` · meta ${s.meta_atingida ? 'atingida' : 'não atingida'}`}</p>
    <div className="grade-dados">
      <div><div className="rotulo">Meta da Sprint</div><div>{meta != null ? <span className="ti-inline"><input value={meta} maxLength={300} onChange={e => setMeta(e.target.value)} />
        <button onClick={async () => { if (await executar(() => api(`${B}/iteracoes/${s.id}`, { method: 'PUT', body: { objetivo: textoOuNulo(meta) } }), 'Meta salva.')) setMeta(null) }}>Salvar</button></span>
        : <>{s.objetivo || <span className="vencido">sem meta</span>} {editar && <button className="link" onClick={() => setMeta(s.objetivo ?? '')}>editar</button>}</>}</div></div>
      <div><div className="rotulo">Pontos</div><div>{s.pontos_prontos} prontos de {s.pontos_planejados}{s.capacidade_pontos ? ` · capacidade ${s.capacidade_pontos}` : ''}</div></div>
      <div><div className="rotulo">Horas apontadas</div><div>{dec(s.horas_apontadas)}{s.capacidade_horas ? ` de ${dec(s.capacidade_horas)}` : ''}</div></div>
    </div>
    <div className="botoes">
      {editar && s.status === 'PLANEJADA' && <button onClick={() => api(`${B}/iteracoes/${s.id}/sugestao`).then(setSug).catch(e => setErro(e.message))}>Sugerir Sprint Backlog</button>}
      {editar && s.status === 'PLANEJADA' && <button className="primario" onClick={() => executar(() => api(`${B}/iteracoes/${s.id}/iniciar`, { method: 'POST' }), 'Sprint iniciada.')}>Iniciar sprint</button>}
      {editar && s.status === 'EM_ANDAMENTO' && <button className="primario" onClick={async () => {
        if (!(await confirmar('Encerrar a sprint? O que não ficou pronto volta ao Product Backlog.'))) return
        const atingida = await confirmar('A Meta da Sprint foi atingida?')
        executar(() => api(`${B}/iteracoes/${s.id}/encerrar`, { method: 'POST', body: { meta_atingida: atingida } }),
          'Sprint encerrada: o que não ficou pronto voltou ao Product Backlog.')
      }}>Encerrar sprint</button>}
      {pode('TIP_SPRINTS', 'consultar') && s.status !== 'ENCERRADA' && <button onClick={() => setCer('DAILY')}>Registrar daily</button>}
      {pode('TIP_SPRINTS', 'incluir') && <button onClick={() => setCer(s.status === 'PLANEJADA' ? 'PLANEJAMENTO' : 'REVISAO')}>Registrar cerimônia</button>}
    </div>
    {sug && <div className="card ti-sugestao"><h3>Sugestão pela fila equilibrada</h3>
      <p className="muted">Capacidade {sug.capacidade_pontos} pt (velocidade média {sug.velocidade_media ?? '—'}) · já na sprint {sug.ja_na_sprint} · sugerido {sug.total_sugerido}</p>
      <ul>{sug.sugeridos.map((x: any) => <li key={x.item_id}>#{x.item_id} {x.titulo} · {x.esforco} pt · <span className="muted">{x.motivo}</span></li>)}</ul>
      {sug.fora.length > 0 && <><b>Ficaram de fora</b><ul>{sug.fora.map((x: any) => <li key={x.item_id} className="muted">#{x.item_id} {x.titulo} — {x.fora_por}</li>)}</ul></>}
      <div className="botoes"><button onClick={() => setSug(null)}>Fechar</button>
        <button className="primario" disabled={!sug.sugeridos.length} onClick={async () => { if (await itens(sug.sugeridos.map((x: any) => x.item_id))) setSug(null) }}>Colocar na sprint</button></div></div>}
    <h3>Burndown</h3><Burndown dados={s.burndown} />
    <h3>Sprint Backlog</h3>
    <div className="tabela"><table><thead><tr><th>#</th><th>Item</th><th>Situação</th><th>Responsável</th><th className="num">Pontos</th><th /></tr></thead><tbody>
      {s.itens.map((i: any) => <tr key={i.id}><td>{i.id}</td><td>{onAbrirItem ? <button className="link" onClick={() => onAbrirItem(i.id)}>{i.titulo}</button> : i.titulo}</td>
        <td><Situacao s={i.status} /></td><td>{i.responsavel ?? '—'}</td><td className="num">{i.esforco ?? '—'}</td>
        <td>{editar && !['PRONTO_PARA_PUBLICAR', 'PUBLICADO'].includes(i.status) && <button className="link" onClick={() => itens([], [i.id])}>tirar</button>}</td></tr>)}
    </tbody></table>{!s.itens.length && <div className="vazio">Nenhum item. Use a sugestão ou mova itens para a sprint no item.</div>}</div>
    <h3>Cerimônias</h3>
    {!s.cerimonias.length && <div className="vazio">Nenhuma registrada.</div>}
    {s.cerimonias.map((c: any) => <div key={c.id} className="ti-cerimonia"><b>{CERIMONIAS[c.tipo]}</b> · {dataBR(c.data)} · {c.duracao_min} min
      {c.notas && <p style={{ whiteSpace: 'pre-wrap' }}>{c.notas}</p>}{c.impedimentos && <p className="vencido">Impedimentos: {c.impedimentos}</p>}
      {c.acoes.length > 0 && <ul>{c.acoes.map((a: any) => <li key={a.id}>{a.descricao} <Situacao s={a.status} />{a.prazo && ` · até ${dataBR(a.prazo)}`}</li>)}</ul>}</div>)}
    {cer && <RegistrarCerimonia sprint={s} tipoInicial={cer} onFechar={() => setCer('')} onFeito={() => { setCer(''); carregar() }} />}
  </Modal>
}

function QualidadeProjeto({ projeto }: { projeto: any }) {
  const { pode } = useAuth()
  const [aba, setAba] = useState<'resumo' | 'requisitos' | 'casos' | 'rastreabilidade'>('resumo')
  const [resumo, setResumo] = useState<any>(null)
  const [reqs, setReqs] = useState<any[]>([])
  const [casos, setCasos] = useState<any[]>([])
  const [rast, setRast] = useState<any[]>([])
  const [form, setForm] = useState<any>(null)
  const [execs, setExecs] = useState<any>(null)
  const carregar = useCallback(() => {
    api(`${B}/projetos/${projeto.id}/qualidade`).then(setResumo).catch(e => setErro(e.message))
    api<any[]>(`${B}/projetos/${projeto.id}/requisitos`).then(setReqs).catch(() => undefined)
    api<any[]>(`${B}/projetos/${projeto.id}/casos`).then(setCasos).catch(() => undefined)
    api<any[]>(`${B}/projetos/${projeto.id}/rastreabilidade`).then(setRast).catch(() => undefined)
  }, [projeto.id])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const salvar = async () => {
    const ehReq = form._tipo === 'req'
    const corpo = ehReq ? { tipo: form.tipo, titulo: form.titulo, descricao: form.descricao, prioridade: form.prioridade, epico_id: idOuNulo(form.epico_id) }
      : { titulo: form.titulo, tipo: form.tipo, requisito_id: idOuNulo(form.requisito_id), item_id: idOuNulo(form.item_id), pre_condicoes: textoOuNulo(form.pre_condicoes),
        passos: form.passos, resultado_esperado: form.resultado_esperado, automatizado: !!form.automatizado, ativo: form.ativo !== false }
    const url = ehReq ? (form.id ? `${B}/requisitos/${form.id}` : `${B}/projetos/${projeto.id}/requisitos`) : (form.id ? `${B}/casos/${form.id}` : `${B}/projetos/${projeto.id}/casos`)
    if (await executar(() => api(url, { method: form.id ? 'PUT' : 'POST', body: corpo }), 'Salvo.')) setForm(null)
  }
  return <>
    <Mensagens />
    <div className="abas">{(['resumo', 'requisitos', 'casos', 'rastreabilidade'] as const).map(a => <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>
      {{ resumo: 'Resumo', requisitos: 'Requisitos', casos: 'Casos de teste', rastreabilidade: 'Rastreabilidade' }[a]}</button>)}</div>
    {aba === 'resumo' && resumo && <>
      <div className="cards">
        <Kpi rotulo="Cobertura dos requisitos" valor={pct(resumo.cobertura_pct)} detalhe="requisitos com caso de teste" />
        <Kpi rotulo="Casos ativos" valor={resumo.casos} detalhe={`${resumo.automatizados} automatizados`} />
        <Kpi rotulo="Falhando" valor={resumo.resultados.FALHOU} alerta={resumo.resultados.FALHOU > 0} />
        <Kpi rotulo="Defeitos abertos" valor={resumo.defeitos.abertos} alerta={resumo.defeitos.abertos > 0} />
      </div>
      <div className="ti-duas">
        <div><h3>Último resultado dos testes</h3><Barras linhas={Object.entries(resumo.resultados).map(([k, v]) => ({ nome: k, valor: v as number }))} rotulo={k => RESULTADO[k]} /></div>
        <div><h3>Requisitos por situação</h3><Barras linhas={Object.entries(resumo.requisitos).map(([k, v]) => ({ nome: k, valor: v as number }))} rotulo={k => SITUACAO[k] ?? k} /></div>
        <div><h3>Defeitos por origem</h3><Barras linhas={Object.entries(resumo.defeitos.por_origem).map(([k, v]) => ({ nome: k, valor: v as number }))}
          rotulo={k => ({ TESTE: 'Teste', POS_IMPLANTACAO: 'Depois da implantação', REVISAO: 'Revisão', OUTRA: 'Outra' } as any)[k]} /></div>
        <div><h3>Revisões de código</h3><Barras linhas={Object.entries(resumo.revisoes).map(([k, v]) => ({ nome: k, valor: v as number }))} rotulo={k => SITUACAO[k] ?? k} /></div>
      </div>
    </>}
    {aba === 'requisitos' && <>
      {pode('TIP_QUALIDADE', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setForm({ _tipo: 'req', tipo: 'FUNCIONAL', titulo: '', descricao: '', prioridade: 'DEVE', epico_id: '' })}>Novo requisito</button></div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Requisito</th><th>Tipo</th><th>MoSCoW</th><th>Situação</th><th /></tr></thead><tbody>
        {reqs.map(q => <tr key={q.id}><td>{q.codigo}</td><td>{q.titulo}<div className="muted">{q.descricao}</div></td><td>{TIPOS_REQ[q.tipo]}</td><td>{q.prioridade}</td>
          <td><Situacao s={q.status} /></td><td>{pode('TIP_QUALIDADE', 'alterar') && <>
            {q.status === 'RASCUNHO' && <button className="link" onClick={() => executar(() => api(`${B}/requisitos/${q.id}/status`, { method: 'POST', body: { status: 'APROVADO' } }))}>aprovar</button>}
            {q.status === 'IMPLEMENTADO' && <button className="link" onClick={() => executar(() => api(`${B}/requisitos/${q.id}/status`, { method: 'POST', body: { status: 'VALIDADO' } }))}>validar</button>}
            {q.status !== 'DESCARTADO' && <> <button className="link" onClick={() => setForm({ _tipo: 'req', ...q, epico_id: q.epico_id ?? '' })}>editar</button>{' '}
              <button className="link" onClick={() => executar(() => api(`${B}/requisitos/${q.id}/status`, { method: 'POST', body: { status: 'DESCARTADO' } }))}>descartar</button></>}</>}</td></tr>)}
      </tbody></table>{!reqs.length && <div className="vazio">Nenhum requisito.</div>}</div>
    </>}
    {aba === 'casos' && <>
      {pode('TIP_QUALIDADE', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setForm({ _tipo: 'caso', titulo: '', tipo: 'ACEITE', requisito_id: '', item_id: '',
        pre_condicoes: '', passos: '', resultado_esperado: '', automatizado: false })}>Novo caso de teste</button></div>}
      <div className="tabela"><table><thead><tr><th>Código</th><th>Caso</th><th>Tipo</th><th>Requisito / item</th><th>Último resultado</th><th /></tr></thead><tbody>
        {casos.map(c => <tr key={c.id}><td>{c.codigo}</td><td>{c.titulo}{c.automatizado && <span className="muted"> · automatizado</span>}{!c.ativo && <span className="muted"> · inativo</span>}</td>
          <td>{TIPOS_CASO[c.tipo]}</td><td>{reqs.find(q => q.id === c.requisito_id)?.codigo ?? ''}{c.item_id ? ` #${c.item_id}` : ''}</td><td><Resultado r={c.ultimo} /></td>
          <td>{pode('TIP_QUALIDADE', 'executar_testes') && <button className="link" onClick={() => executarCaso(c, c.item_id, executar)}>executar</button>}{' '}
            <button className="link" onClick={() => api<any[]>(`${B}/casos/${c.id}/execucoes`).then(l => setExecs({ caso: c, lista: l })).catch(e => setErro(e.message))}>execuções</button>{' '}
            {pode('TIP_QUALIDADE', 'alterar') && <button className="link" onClick={() => setForm({ _tipo: 'caso', ...c, requisito_id: c.requisito_id ?? '', item_id: c.item_id ?? '' })}>editar</button>}</td></tr>)}
      </tbody></table>{!casos.length && <div className="vazio">Nenhum caso de teste.</div>}</div>
    </>}
    {aba === 'rastreabilidade' && <>
      <p className="muted">Demanda → requisito → item → teste → release. Linhas com lacuna mostram o que falta ligar.</p>
      <div className="tabela"><table><thead><tr><th>Demanda</th><th>Requisito</th><th>Itens</th><th>Testes</th><th>Lacuna</th></tr></thead><tbody>
        {rast.map((l, k) => <tr key={k}><td>{l.demanda ?? '—'}</td><td>{l.requisito ? `${l.requisito.codigo} — ${l.requisito.titulo}` : '—'}</td>
          <td>{l.itens.map((i: any) => <div key={i.id}>#{i.id} {i.titulo} <Situacao s={i.status} />{i.release && <span className="muted"> · {i.release}</span>}</div>)}</td>
          <td>{l.testes.map((c: any) => <div key={c.codigo}>{c.codigo} <Resultado r={c.ultimo} /></div>)}{!l.testes.length && <span className="vencido">sem teste</span>}</td>
          <td className={l.lacuna ? 'vencido' : ''}>{l.lacuna ?? ''}</td></tr>)}
      </tbody></table>{!rast.length && <div className="vazio">Nada para rastrear ainda.</div>}</div>
    </>}
    {form && <Modal titulo={form._tipo === 'req' ? (form.id ? `Requisito ${form.codigo}` : 'Novo requisito') : (form.id ? `Caso ${form.codigo}` : 'Novo caso de teste')} onFechar={() => setForm(null)} largo>
      <div className="form">
        <label className="span2">Título<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} maxLength={150} /></label>
        {form._tipo === 'req' ? <>
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{Object.entries(TIPOS_REQ).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
          <label>Prioridade (MoSCoW)<select value={form.prioridade} onChange={e => setForm({ ...form, prioridade: e.target.value })}>
            <option value="DEVE">Deve ter</option><option value="DEVERIA">Deveria ter</option><option value="PODERIA">Poderia ter</option></select></label>
          {projeto.epicos?.length > 0 && <label>Épico<select value={form.epico_id} onChange={e => setForm({ ...form, epico_id: e.target.value })}>
            <option value="">—</option>{projeto.epicos.map((e: any) => <option key={e.id} value={e.id}>{e.titulo}</option>)}</select></label>}
          <label className="span2">Descrição<textarea rows={4} value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
        </> : <>
          <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{Object.entries(TIPOS_CASO).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
          <label>Requisito<select value={form.requisito_id} onChange={e => setForm({ ...form, requisito_id: e.target.value })}>
            <option value="">—</option>{reqs.filter(q => q.status !== 'DESCARTADO').map(q => <option key={q.id} value={q.id}>{q.codigo} — {q.titulo}</option>)}</select></label>
          <label>Item (#)<input type="number" min={1} value={form.item_id} onChange={e => setForm({ ...form, item_id: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={!!form.automatizado} onChange={e => setForm({ ...form, automatizado: e.target.checked })} /> Automatizado</label>
          <label className="span2">Pré-condições<textarea rows={2} value={form.pre_condicoes ?? ''} onChange={e => setForm({ ...form, pre_condicoes: e.target.value })} /></label>
          <label className="span2">Passos<textarea rows={4} value={form.passos} onChange={e => setForm({ ...form, passos: e.target.value })} /></label>
          <label className="span2">Resultado esperado<textarea rows={2} value={form.resultado_esperado} onChange={e => setForm({ ...form, resultado_esperado: e.target.value })} /></label>
          {form.id && <label className="check"><input type="checkbox" checked={form.ativo !== false} onChange={e => setForm({ ...form, ativo: e.target.checked })} /> Ativo</label>}
        </>}
      </div>
      <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
    </Modal>}
    {execs && <Modal titulo={`Execuções de ${execs.caso.codigo}`} onFechar={() => setExecs(null)} protegido={false}>
      <div className="tabela"><table><thead><tr><th>Quando</th><th>Resultado</th><th>Quem</th><th>Item</th><th>Observação</th></tr></thead><tbody>
        {execs.lista.map((e: any) => <tr key={e.id}><td>{quando(e.executado_em ?? e.criado_em)}</td><td><Resultado r={e.resultado} /></td><td>{e.executado_por}</td>
          <td>{e.item_id ? `#${e.item_id}` : ''}</td><td>{e.observacao ?? ''}</td></tr>)}</tbody></table>
        {!execs.lista.length && <div className="vazio">Nunca executado.</div>}</div>
    </Modal>}
  </>
}

function EquipeProjeto({ p, recarregar }: { p: any; recarregar: () => void }) {
  const { pode } = useAuth()
  const pessoas = usePessoas()
  const { executar, Mensagens } = useAcao(recarregar)
  const [m, setM] = useState({ usuario_id: '', papel: 'DEV', horas_semana: '40' })
  const [cols, setCols] = useState<any>(null)
  const [dod, setDod] = useState<string | null>(null)
  const alterar = pode('TIP_PORTFOLIO', 'alterar') && !['ENCERRADO', 'CANCELADO'].includes(p.status)
  return <>
    <Mensagens />
    <h3>Time</h3>
    <div className="tabela"><table><thead><tr><th>Pessoa</th><th>Papel</th><th className="num">Horas/semana</th><th /></tr></thead><tbody>
      {p.membros.map((x: any) => <tr key={x.id}><td>{x.nome}</td><td>{PAPEIS_PROJETO[x.papel]}</td><td className="num">{x.horas_semana}</td>
        <td>{alterar && <button className="link" onClick={async () => { if (await confirmar(`Tirar ${x.nome} do time?`)) executar(() => api(`${B}/membros/${x.id}`, { method: 'DELETE' })) }}>tirar</button>}</td></tr>)}
    </tbody></table>{!p.membros.length && <div className="vazio">Ninguém no time.</div>}</div>
    {alterar && <div className="filtros">
      <label>Pessoa<select value={m.usuario_id} onChange={e => setM({ ...m, usuario_id: e.target.value })}><option value="">—</option>
        {pessoas.map(x => <option key={x.id} value={x.id}>{x.nome}</option>)}</select></label>
      <label>Papel<select value={m.papel} onChange={e => setM({ ...m, papel: e.target.value })}>{Object.entries(PAPEIS_PROJETO).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      <label>Horas/semana<input type="number" min={1} max={60} value={m.horas_semana} onChange={e => setM({ ...m, horas_semana: e.target.value })} /></label>
      <button disabled={!m.usuario_id} onClick={() => executar(() => api(`${B}/projetos/${p.id}/membros`, { method: 'POST', body: { usuario_id: Number(m.usuario_id),
        papel: m.papel, horas_semana: Number(m.horas_semana) } }), 'Pessoa incluída.')}>Incluir</button></div>}
    <h3>Épicos</h3>
    <ul>{p.epicos.map((e: any) => <li key={e.id}>{e.titulo} <Situacao s={e.status} />{alterar && e.status === 'ABERTO' && <> · <button className="link" onClick={() =>
      executar(() => api(`${B}/epicos/${e.id}`, { method: 'PUT', body: { titulo: e.titulo, descricao: e.descricao, status: 'CONCLUIDO', ordem: e.ordem } }))}>concluir</button></>}</li>)}</ul>
    {!p.epicos.length && <div className="vazio">Nenhum épico.</div>}
    {pode('TIP_BACKLOG', 'incluir') && <div className="botoes"><button onClick={async () => {
      const t = await pedirTexto('Título do épico')
      if (t) executar(() => api(`${B}/projetos/${p.id}/epicos`, { method: 'POST', body: { titulo: t } }), 'Épico criado.')
    }}>Novo épico</button></div>}
    <h3>Quadro: colunas e limites de WIP</h3>
    {cols ? <><div className="tabela"><table><thead><tr><th>Coluna</th><th>Rótulo</th><th className="num">Limite de WIP</th></tr></thead><tbody>
      {p.colunas.map((c: any) => <tr key={c.status}><td>{SITUACAO[c.status]}</td>
        <td><input value={cols[c.status]?.rotulo ?? c.rotulo} maxLength={40} onChange={e => setCols({ ...cols, [c.status]: { ...cols[c.status], rotulo: e.target.value } })} /></td>
        <td className="num"><input type="number" min={0} max={99} value={cols[c.status]?.wip ?? c.wip ?? ''} onChange={e => setCols({ ...cols, [c.status]: { ...cols[c.status], wip: e.target.value === '' ? null : Number(e.target.value) } })} /></td></tr>)}
    </tbody></table></div><div className="botoes"><button onClick={() => setCols(null)}>Cancelar</button><button className="primario" onClick={async () => {
      if (await executar(() => api(`${B}/projetos/${p.id}`, { method: 'PUT', body: { colunas: cols } }), 'Quadro salvo.')) setCols(null)
    }}>Salvar</button></div></>
      : <><p className="muted">{p.colunas.filter((c: any) => !c.oculta).map((c: any) => `${c.rotulo}${c.wip ? ` (${c.wip})` : ''}`).join(' → ')}</p>
        {alterar && <div className="botoes"><button onClick={() => setCols(p.colunas_personalizadas ?? {})}>Personalizar</button></div>}</>}
    <h3>Definição de Pronto</h3>
    {dod != null ? <><textarea rows={6} value={dod} onChange={e => setDod(e.target.value)} style={{ width: '100%' }} />
      <p className="muted">Um critério por linha. Vazio volta ao padrão da empresa.</p>
      <div className="botoes"><button onClick={() => setDod(null)}>Cancelar</button><button className="primario" onClick={async () => {
        if (await executar(() => api(`${B}/projetos/${p.id}`, { method: 'PUT', body: { definicao_pronto: dod.trim() || null } }), 'Definição de Pronto salva.')) setDod(null)
      }}>Salvar</button></div></>
      : <><ul>{p.definicao_pronto_lista.map((t: string, k: number) => <li key={k}>{t}</li>)}</ul>
        {alterar && <div className="botoes"><button onClick={() => setDod(p.definicao_pronto ?? p.definicao_pronto_lista.join('\n'))}>Editar</button></div>}</>}
  </>
}

function Mudancas({ p, recarregar }: { p: any; recarregar: () => void }) {
  const { pode } = useAuth()
  const { executar, Mensagens } = useAcao(recarregar)
  const [f, setF] = useState<any>(null)
  return <>
    <Mensagens />
    <p className="muted">Com o projeto em andamento, mudança de escopo, prazo ou orçamento passa por solicitação de mudança e aprovação.</p>
    {pode('TIP_BACKLOG', 'consultar') && !['ENCERRADO', 'CANCELADO'].includes(p.status) && <div className="botoes">
      <button className="primario" onClick={() => setF({ tipo: 'PRAZO', descricao: '', justificativa: '', impacto: '', nova_data: '', novas_horas: '' })}>Solicitar mudança</button></div>}
    <div className="tabela"><table><thead><tr><th>Quando</th><th>Tipo</th><th>Descrição</th><th>Solicitante</th><th>Situação</th><th>Decisão</th></tr></thead><tbody>
      {p.mudancas.map((mu: any) => <tr key={mu.id}><td>{dataBR(mu.criado_em)}</td><td>{mu.tipo}</td>
        <td>{mu.descricao}<div className="muted">{mu.justificativa}{mu.nova_data && ` · nova data ${dataBR(mu.nova_data)}`}{mu.novas_horas && ` · ${mu.novas_horas} h`}</div></td>
        <td>{mu.solicitante}</td><td><Situacao s={mu.status} /></td>
        <td>{mu.status === 'SOLICITADA' && pode('TIP_PORTFOLIO', 'aprovar_mudanca') ? <>
          <button className="link" onClick={async () => { const parecer = await pedirTexto('Parecer (opcional)'); executar(() => api(`${B}/mudancas/${mu.id}/decidir`, { method: 'POST', body: { aprovado: true, parecer: parecer || null } }), 'Mudança aprovada.') }}>aprovar</button>{' '}
          <button className="link" onClick={async () => { const parecer = await pedirTexto('Por que recusar?'); if (parecer) executar(() => api(`${B}/mudancas/${mu.id}/decidir`, { method: 'POST', body: { aprovado: false, parecer } }), 'Mudança recusada.') }}>recusar</button></>
          : <>{mu.decidido_por ?? ''}{mu.parecer && <div className="muted">{mu.parecer}</div>}</>}</td></tr>)}
    </tbody></table>{!p.mudancas.length && <div className="vazio">Nenhuma mudança solicitada.</div>}</div>
    {f && <Modal titulo="Solicitação de mudança" onFechar={() => setF(null)}>
      <div className="form">
        <label>Tipo<select value={f.tipo} onChange={e => setF({ ...f, tipo: e.target.value })}><option value="ESCOPO">Escopo</option><option value="PRAZO">Prazo</option><option value="ORCAMENTO">Orçamento</option></select></label>
        {f.tipo === 'PRAZO' && <label>Nova data<input type="date" value={f.nova_data} onChange={e => setF({ ...f, nova_data: e.target.value })} /></label>}
        {f.tipo === 'ORCAMENTO' && <label>Novo orçamento (horas)<input type="number" min={1} value={f.novas_horas} onChange={e => setF({ ...f, novas_horas: e.target.value })} /></label>}
        <label className="span2">O que muda<textarea rows={2} value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} /></label>
        <label className="span2">Justificativa<textarea rows={2} value={f.justificativa} onChange={e => setF({ ...f, justificativa: e.target.value })} /></label>
        <label className="span2">Impacto<textarea rows={2} value={f.impacto} onChange={e => setF({ ...f, impacto: e.target.value })} /></label>
      </div>
      <div className="botoes"><button onClick={() => setF(null)}>Cancelar</button><button className="primario" onClick={async () => {
        if (await executar(() => api(`${B}/projetos/${p.id}/mudancas`, { method: 'POST', body: { tipo: f.tipo, descricao: f.descricao, justificativa: f.justificativa,
          impacto: textoOuNulo(f.impacto), nova_data: f.nova_data || null, novas_horas: idOuNulo(f.novas_horas) } }), 'Mudança solicitada.')) setF(null)
      }}>Solicitar</button></div>
    </Modal>}
  </>
}

export function ProjetoDetalhe() {
  const { id } = useParams()
  const { pode } = useAuth()
  const [p, setP] = useState<any>(null)
  const [aba, setAba] = useState<'quadro' | 'backlog' | 'sprints' | 'qualidade' | 'mudancas' | 'equipe' | 'demandas' | 'historico'>('quadro')
  const [item, setItem] = useState<number | null>(() => Number(new URLSearchParams(window.location.search).get('item')) || null)
  const [novoItem, setNovoItem] = useState(false)
  const [sprint, setSprint] = useState<number | null>(null)
  const [novaSprint, setNovaSprint] = useState(false)
  const [versao, setVersao] = useState(0)
  const carregar = useCallback(() => { api(`${B}/projetos/${id}`).then(setP).catch(e => setErro(e.message)); setVersao(v => v + 1) }, [id])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  if (!p) return <><Mensagens /><div className="carregando">Carregando…</div></>
  const acao = async (a: string, pergunta?: string) => {
    let motivo: string | null = null
    if (pergunta) { motivo = await pedirTexto(pergunta); if (!motivo) return }
    else if (!(await confirmar(`Confirmar: ${a} o projeto?`))) return
    executar(() => api(`${B}/projetos/${p.id}/acao/${a}`, { method: 'POST', body: { motivo } }))
  }
  const sustentacao = p.categoria === 'SUSTENTACAO'
  return <>
    <div className="topo"><h1>{p.codigo} — {p.nome}</h1>
      <div className="botoes">
        {pode('TIP_BACKLOG', 'incluir') && !['ENCERRADO', 'CANCELADO'].includes(p.status) && <button className="primario" onClick={() => setNovoItem(true)}>Novo item</button>}
        {pode('TIP_APROVACAO', 'aprovar') && p.aguardando_aprovacao && <button className="primario" onClick={async () => {
          const motivo = await pedirTexto('Comentário da aprovação (opcional)')
          executar(() => api(`${B}/projetos/${p.id}/aprovar`, { method: 'POST', body: { motivo: motivo || null } }), 'Projeto aprovado.')
        }}>Aprovar projeto</button>}
        {pode('TIP_PORTFOLIO', 'alterar') && p.status === 'PROPOSTO' && !p.aguardando_aprovacao && <button onClick={() => acao('iniciar')}>Iniciar</button>}
        {pode('TIP_PORTFOLIO', 'alterar') && p.status === 'SUSPENSO' && <button onClick={() => acao('iniciar')}>Retomar</button>}
        {pode('TIP_PORTFOLIO', 'alterar') && ['EM_ANDAMENTO', 'EM_HOMOLOGACAO'].includes(p.status) && !sustentacao && <button onClick={() => acao('suspender', 'Motivo da suspensão')}>Suspender</button>}
        {pode('TIP_PORTFOLIO', 'encerrar') && !['ENCERRADO', 'CANCELADO'].includes(p.status) && !sustentacao && <>
          <button onClick={() => acao('encerrar')}>Encerrar</button><button onClick={() => acao('cancelar', 'Motivo do cancelamento')}>Cancelar</button></>}
      </div></div>
    <p><Link to="/ti/portfolio">← Portfólio</Link></p>
    <Mensagens />
    {p.aguardando_aprovacao && <div className="aviso">Projeto proposto: aguardando a aprovação do gestor de TI. Até lá dá para
      montar o backlog, mas o quadro e as sprints não andam.</div>}
    {p.aprovado_por && <p className="muted">Aprovado pelo gestor de TI ({p.aprovado_por}) em {dataBR(p.aprovado_em)}
      {p.parecer_aprovacao && ` — ${p.parecer_aprovacao}`}</p>}
    <div className="grade-dados">
      <div><div className="rotulo">Situação</div><div><Situacao s={p.status} />{p.atrasado && <span className="vencido"> · atrasado</span>}</div></div>
      <div><div className="rotulo">Método</div><div>{METODOS[p.metodo]} · {CATEGORIAS_PRJ[p.categoria]}</div></div>
      <div><div className="rotulo">Progresso</div><div>{p.progresso}% · {p.itens} itens</div></div>
      <div><div className="rotulo">Prazo</div><div>{dataBR(p.inicio) || '—'} a {dataBR(p.previsao_fim) || '—'}</div></div>
      <div><div className="rotulo">Horas</div><div>{dec(p.horas_apontadas)}{p.orcamento_horas ? ` de ${p.orcamento_horas}` : ''}</div></div>
      <div><div className="rotulo">Velocidade</div><div>{p.velocidade != null ? `${p.velocidade} pt/sprint` : '—'}</div></div>
      <div><div className="rotulo">Patrocinador · PO</div><div>{p.patrocinador ?? '—'} · {p.po ?? '—'}</div></div>
      <div><div className="rotulo">Scrum Master · Tech Lead</div><div>{p.scrum_master ?? '—'} · {p.tech_lead ?? '—'}</div></div>
    </div>
    <p className="muted" style={{ whiteSpace: 'pre-wrap' }}>{p.objetivo}</p>
    <div className="abas">{([['quadro', 'Quadro'], ['backlog', 'Backlog equilibrado'], ['sprints', 'Sprints'], ['qualidade', 'Qualidade'], ['mudancas', 'Mudanças'],
      ['equipe', 'Time e configuração'], ['demandas', `Demandas (${p.demandas.length})`], ['historico', 'Histórico']] as const)
      .filter(([k]) => (k !== 'qualidade' || pode('TIP_QUALIDADE')) && (k !== 'sprints' || pode('TIP_SPRINTS')))
      .map(([k, t]) => <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{t}</button>)}</div>
    {aba === 'quadro' && <Quadro projeto={p} onAbrir={setItem} versao={versao} />}
    {aba === 'backlog' && <FilaEquilibrada projetoId={p.id} onAbrir={id => setItem(id)} />}
    {aba === 'sprints' && <>
      {pode('TIP_SPRINTS', 'incluir') && !['ENCERRADO', 'CANCELADO'].includes(p.status) && <div className="botoes"><button className="primario" onClick={() => setNovaSprint(true)}>Nova sprint</button></div>}
      <div className="tabela"><table><thead><tr><th>Sprint</th><th>Meta</th><th>Período</th><th>Situação</th><th className="num">Comprometido</th><th className="num">Entregue</th></tr></thead><tbody>
        {p.iteracoes.map((s: any) => <tr key={s.id} className="clicavel" onClick={() => setSprint(s.id)}><td>{s.nome}</td><td>{s.objetivo ?? '—'}</td>
          <td>{dataBR(s.inicio)} a {dataBR(s.fim)}</td><td><Situacao s={s.status} /></td><td className="num">{s.pontos_comprometidos ?? '—'}</td>
          <td className="num">{s.pontos_entregues ?? '—'}{s.meta_atingida != null && (s.meta_atingida ? ' · meta ok' : ' · meta não')}</td></tr>)}
      </tbody></table>{!p.iteracoes.length && <div className="vazio">Nenhuma sprint.</div>}</div>
    </>}
    {aba === 'qualidade' && <QualidadeProjeto projeto={p} />}
    {aba === 'mudancas' && <Mudancas p={p} recarregar={carregar} />}
    {aba === 'equipe' && <EquipeProjeto p={p} recarregar={carregar} />}
    {aba === 'demandas' && <div className="tabela"><table><thead><tr><th>Número</th><th>Título</th><th>Situação</th></tr></thead><tbody>
      {p.demandas.map((d: any) => <tr key={d.id}><td><Link to={`/ti/demandas/${d.id}`}>{d.numero}</Link></td><td>{d.titulo}</td><td><Situacao s={d.status} /></td></tr>)}
    </tbody></table>{!p.demandas.length && <div className="vazio">Nenhuma demanda ligada.</div>}</div>}
    {aba === 'historico' && <Historico h={p.historico} />}
    {item && <ItemGaveta key={item} id={item} projeto={p} onFechar={() => setItem(null)} onMudou={() => setVersao(v => v + 1)} onAbrir={setItem} />}
    {novoItem && <FormItem projeto={p} onFechar={() => setNovoItem(false)} onSalvo={id => { setNovoItem(false); setVersao(v => v + 1); setItem(id) }} />}
    {sprint && <SprintDetalhe id={sprint} onFechar={() => setSprint(null)} onMudou={carregar} onAbrirItem={id => { setSprint(null); setItem(id) }} />}
    {novaSprint && <NovaSprint projeto={p} onFechar={() => setNovaSprint(false)} onSalvo={id => { setNovaSprint(false); carregar(); setSprint(id) }} />}
  </>
}

// ---- sprints (todas) --------------------------------------------------------------------------------------------------

export function SprintsTI() {
  const nav = useNavigate()
  const [lista, setLista] = useState<any[]>([])
  const [ativas, setAtivas] = useState(true)
  const [aberta, setAberta] = useState<number | null>(null)
  const [acoes, setAcoes] = useState<any[]>([])
  const carregar = useCallback(() => {
    api<any[]>(`${B}/iteracoes?ativas=${ativas}`).then(setLista).catch(e => setErro(e.message))
    api<any[]>(`${B}/acoes-melhoria`).then(setAcoes).catch(() => undefined)
  }, [ativas])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  return <>
    <div className="topo"><h1>Sprints e cerimônias</h1></div>
    <p className="muted">Sprint de até um mês: planejamento (meta e Sprint Backlog), daily de 15 minutos, desenvolvimento nas 5 etapas, incremento,
      revisão com os interessados e retrospectiva com ações de melhoria.</p>
    <Mensagens />
    <div className="filtros"><label className="check"><input type="checkbox" checked={ativas} onChange={e => setAtivas(e.target.checked)} /> Só as não encerradas</label></div>
    <div className="tabela"><table><thead><tr><th>Projeto</th><th>Sprint</th><th>Meta</th><th>Período</th><th>Situação</th><th className="num">Pontos</th></tr></thead><tbody>
      {lista.map(s => <tr key={s.id} className="clicavel" onClick={() => setAberta(s.id)}><td>{s.projeto} — {s.projeto_nome}</td><td>{s.nome}</td><td>{s.objetivo ?? '—'}</td>
        <td>{dataBR(s.inicio)} a {dataBR(s.fim)}</td><td><Situacao s={s.status} /></td><td className="num">{s.pontos_entregues ?? '—'} / {s.pontos_comprometidos ?? '—'}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhuma sprint.</div>}</div>
    <h2>Ações de melhoria em aberto</h2>
    <div className="tabela"><table><thead><tr><th>Ação</th><th>De</th><th>Responsável</th><th>Prazo</th><th /></tr></thead><tbody>
      {acoes.map(a => <tr key={a.id}><td>{a.descricao}</td><td>{CERIMONIAS[a.cerimonia]} de {dataBR(a.data_cerimonia)}</td><td>{a.responsavel ?? '—'}</td>
        <td className={a.atrasada ? 'vencido' : ''}>{dataBR(a.prazo) || '—'}</td>
        <td><button className="link" onClick={() => executar(() => api(`${B}/acoes-melhoria/${a.id}`, { method: 'PUT', body: { status: 'CONCLUIDA' } }), 'Ação concluída.')}>concluir</button>{' '}
          <button className="link" onClick={() => executar(() => api(`${B}/acoes-melhoria/${a.id}`, { method: 'PUT', body: { status: 'CANCELADA' } }))}>cancelar</button></td></tr>)}
    </tbody></table>{!acoes.length && <div className="vazio">Nenhuma ação aberta.</div>}</div>
    {aberta && <SprintDetalhe id={aberta} onFechar={() => setAberta(null)} onMudou={carregar}
      onAbrirItem={id => { const s = lista.find(x => x.id === aberta); nav(`/ti/projetos/${s?.projeto_id}?item=${id}`) }} />}
  </>
}

// ---- painel técnico (equipe) ---------------------------------------------------------------------------------------------

export function EquipeTI() {
  const [d, setD] = useState<any>(null)
  const [aponts, setAponts] = useState<any[]>([])
  const carregar = useCallback(() => {
    api(`${B}/painel/equipe`).then(setD).catch(e => setErro(e.message))
    api<any[]>(`${B}/apontamentos?dias=14`).then(setAponts).catch(() => undefined)
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const total = useMemo(() => aponts.reduce((s, a) => s + a.horas, 0), [aponts])
  if (!d) return <><h1>Painel da equipe</h1><Mensagens /></>
  return <>
    <div className="topo"><h1>Painel da equipe</h1></div>
    <Mensagens />
    <div className="cards">
      <Kpi rotulo="Minha fila" valor={d.minha_fila.length} />
      <Kpi rotulo="Revisões para mim" valor={d.revisoes_para_mim.length} alerta={d.revisoes_para_mim.length > 0} />
      <Kpi rotulo="Impedimentos" valor={d.impedimentos.length} alerta={d.impedimentos.length > 0} />
      <Kpi rotulo="Minhas horas (14 dias)" valor={dec(total)} />
    </div>
    <h2>Minha fila</h2>
    <div className="tabela"><table><thead><tr><th>#</th><th>Item</th><th>Situação</th><th>Etapa</th><th>Prioridade</th></tr></thead><tbody>
      {d.minha_fila.map((i: any) => <tr key={i.id}><td>{i.id}</td><td><Link to={`/ti/projetos/${i.projeto_id}?item=${i.id}`}>{i.titulo}</Link>{i.bloqueado && <span className="vencido"> · bloqueado</span>}</td>
        <td><Situacao s={i.status} /></td><td>{ETAPAS_DEV[i.etapa_dev] ?? '—'}</td><td><Prioridade p={i.prioridade} /></td></tr>)}
    </tbody></table>{!d.minha_fila.length && <div className="vazio">Nada atribuído a você.</div>}</div>
    {d.sprints.length > 0 && <><h2>Sprints em andamento</h2><div className="ti-duas">{d.sprints.map((s: any) => <div key={s.id} className="card">
      <h3><Link to={`/ti/projetos/${s.projeto_id}`}>{s.projeto}</Link> · {s.nome}</h3>
      <p className="muted">{s.meta} · {s.pronto} de {s.comprometido} pt · {s.dias_restantes >= 0 ? `${s.dias_restantes} dia(s) restantes` : 'prazo vencido'}</p>
      <Burndown dados={s.burndown} /></div>)}</div></>}
    <h2>Trabalho em andamento × limite</h2>
    {d.quadros.map((q: any) => <div key={q.id} className="ti-wip"><Link to={`/ti/projetos/${q.id}`}>{q.codigo} — {q.nome}</Link>
      <div className="chips">{q.colunas.filter((c: any) => c.quantidade || c.wip).map((c: any) =>
        <span key={c.status} className={`chip${c.estourado ? ' ti-chip-alerta' : ''}`}>{c.rotulo}: {c.quantidade}{c.wip ? ` / ${c.wip}` : ''}</span>)}</div></div>)}
    <h2>Impedimentos</h2>
    <div className="tabela"><table><thead><tr><th>Item</th><th>Projeto</th><th>Motivo</th><th className="num">Dias</th></tr></thead><tbody>
      {d.impedimentos.map((x: any) => <tr key={x.item_id}><td><Link to={`/ti/projetos/${x.projeto_id}?item=${x.item_id}`}>#{x.item_id} {x.titulo}</Link></td>
        <td>{x.projeto}</td><td>{x.motivo}</td><td className="num">{x.dias ?? '—'}</td></tr>)}
    </tbody></table>{!d.impedimentos.length && <div className="vazio">Sem impedimentos.</div>}</div>
    <h2>Ações de melhoria</h2>
    <ul>{d.acoes_melhoria.map((a: any) => <li key={a.id} className={a.vencida ? 'vencido' : ''}>{a.descricao} · {a.responsavel ?? '—'}{a.prazo && ` · até ${dataBR(a.prazo)}`}</li>)}</ul>
    {!d.acoes_melhoria.length && <div className="vazio">Nenhuma em aberto.</div>}
    <h2>Meus apontamentos (14 dias)</h2>
    <div className="tabela"><table><thead><tr><th>Dia</th><th>Atividade</th><th>Item</th><th className="num">Horas</th><th>Descrição</th><th /></tr></thead><tbody>
      {aponts.map(a => <tr key={a.id}><td>{dataBR(a.data)}</td><td>{a.atividade.toLowerCase()}</td><td>{a.item_titulo ?? '—'}</td><td className="num">{dec(a.horas, 2)}</td>
        <td>{a.descricao ?? ''}</td><td><button className="link" onClick={async () => { if (await confirmar('Excluir este apontamento?')) executar(() => api(`${B}/apontamentos/${a.id}`, { method: 'DELETE' })) }}>excluir</button></td></tr>)}
    </tbody></table>{!aponts.length && <div className="vazio">Nenhum apontamento.</div>}</div>
  </>
}

// ---- revisões de código -------------------------------------------------------------------------------------------------

export function RevisoesTI() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [pendentes, setPendentes] = useState(true)
  const carregar = useCallback(() => { api<any[]>(`${B}/revisoes?pendentes=${pendentes}`).then(setLista).catch(e => setErro(e.message)) }, [pendentes])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const responder = async (r: any, aprovado: boolean) => {
    const parecer = await pedirTexto(aprovado ? 'Comentário (opcional)' : 'O que precisa mudar?')
    if (!aprovado && !parecer) return
    executar(() => api(`${B}/revisoes/${r.id}/responder`, { method: 'POST', body: { aprovado, parecer: parecer || null } }), aprovado ? 'Revisão aprovada.' : 'Alterações pedidas.')
  }
  return <>
    <div className="topo"><h1>Revisões de código</h1></div>
    <p className="muted">Todo código passa por outra pessoa antes dos testes. Quem escreveu não aprova a própria revisão.</p>
    <Mensagens />
    <div className="filtros"><label className="check"><input type="checkbox" checked={pendentes} onChange={e => setPendentes(e.target.checked)} /> Só pendentes</label></div>
    <div className="tabela"><table><thead><tr><th>Item</th><th>Autor</th><th>Revisor</th><th>PR / branch</th><th>Pedida</th><th>Situação</th><th /></tr></thead><tbody>
      {lista.map(r => <tr key={r.id}><td><Link to={`/ti/projetos/${r.projeto_id}?item=${r.item_id}`}>#{r.item_id} {r.item_titulo}</Link>{r.para_mim && <b> · para você</b>}</td>
        <td>{r.autor}</td><td>{r.revisor ?? 'qualquer revisor'}</td>
        <td>{r.pull_request ? <a href={r.pull_request} target="_blank" rel="noreferrer noopener">{r.branch || 'pull request'}</a> : r.branch || '—'}{r.commit && <div className="muted">{String(r.commit).slice(0, 10)}</div>}</td>
        <td>{quando(r.solicitada_em)}</td><td><Situacao s={r.status} />{r.parecer && <div className="muted">{r.parecer}</div>}</td>
        <td>{r.status === 'PENDENTE' && pode('TIP_QUALIDADE', 'revisar_codigo') && <><button className="link" onClick={() => responder(r, true)}>aprovar</button>{' '}
          <button className="link" onClick={() => responder(r, false)}>pedir alterações</button></>}</td></tr>)}
    </tbody></table>{!lista.length && <div className="vazio">Nenhuma revisão.</div>}</div>
  </>
}

// ---- releases --------------------------------------------------------------------------------------------------------

export function ReleasesTI() {
  const { pode } = useAuth()
  const [prontos, setProntos] = useState<any[]>([])
  const [lig, setLig] = useState<any>({ releases: [] })
  const [marcados, setMarcados] = useState<number[]>([])
  const [f, setF] = useState<any>(null)
  const [res, setRes] = useState<any>(null)
  const carregar = useCallback(() => {
    api<any[]>(`${B}/releases/prontos`).then(setProntos).catch(e => setErro(e.message))
    api(`${B}/ligacoes`).then(setLig).catch(() => undefined)
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  const minhas = useMemo(() => {
    const ids = new Set(prontos.filter(i => i.release).map(i => i.release.id))
    return lig.releases.filter((r: any) => ids.has(r.id))
  }, [prontos, lig])
  return <>
    <div className="topo"><h1>Releases</h1>
      {pode('TIP_RELEASES', 'incluir') && <button className="primario" disabled={!marcados.length} onClick={() => setF({ release: '', commit_hash: '', ambiente_destino: 'PRODUCAO',
        plano_rollback: '', checklist_migracao: '', data_implantacao: '' })}>Montar release ({marcados.length})</button>}</div>
    <p className="muted">Itens aceitos viram um pacote de release com commit, plano de rollback e checklist. A aprovação e a implantação seguem na
      administração técnica (gestão de mudanças); depois, sincronize para marcar os itens como publicados.</p>
    <Mensagens />
    {res && <div className="ok">Release {res.release}: {res.status}{res.publicados != null && ` · ${res.publicados} publicado(s), ${res.revertidos} revertido(s)`}</div>}
    <h2>Prontos para publicar</h2>
    <div className="tabela"><table><thead><tr><th /><th>#</th><th>Item</th><th>Projeto</th><th>Release</th></tr></thead><tbody>
      {prontos.map(i => <tr key={i.id}><td><input type="checkbox" aria-label="Incluir" disabled={!!i.release} checked={marcados.includes(i.id)}
        onChange={() => setMarcados(m => m.includes(i.id) ? m.filter(x => x !== i.id) : [...m, i.id])} /></td><td>{i.id}</td>
        <td>{i.titulo}{i.emergencial && <b className="vencido"> · emergencial</b>}{i.homologacao_dispensada && <div className="muted">homologação dispensada: {i.homologacao_dispensada}</div>}</td>
        <td>{i.projeto}</td><td>{i.release ? `${i.release.release} · ${i.release.status}` : '—'}</td></tr>)}
    </tbody></table>{!prontos.length && <div className="vazio">Nenhum item aceito esperando publicação.</div>}</div>
    {minhas.length > 0 && <><h2>Releases em curso</h2><div className="tabela"><table><thead><tr><th>Release</th><th>Ambiente</th><th>Situação</th><th /></tr></thead><tbody>
      {minhas.map((r: any) => <tr key={r.id}><td>{r.release}</td><td>{r.ambiente}</td><td>{r.status}</td>
        <td>{pode('TIP_RELEASES', 'publicar') && <button className="link" onClick={() => executar(() => api(`${B}/releases/${r.id}/sincronizar`, { method: 'POST' }).then(setRes))}>sincronizar</button>}</td></tr>)}
    </tbody></table></div></>}
    {f && <Modal titulo="Pacote de release" onFechar={() => setF(null)} largo>
      <div className="form">
        <label>Versão<input value={f.release} maxLength={20} onChange={e => setF({ ...f, release: e.target.value })} placeholder="2026.12.1" /></label>
        <label>Commit<input value={f.commit_hash} maxLength={40} onChange={e => setF({ ...f, commit_hash: e.target.value.trim() })} placeholder="hash do commit" /></label>
        <label>Ambiente<select value={f.ambiente_destino} onChange={e => setF({ ...f, ambiente_destino: e.target.value })}>
          <option value="PRODUCAO">Produção</option><option value="HOMOLOGACAO">Homologação</option><option value="DESENVOLVIMENTO">Desenvolvimento</option></select></label>
        <label>Implantação prevista<input type="datetime-local" value={f.data_implantacao} onChange={e => setF({ ...f, data_implantacao: e.target.value })} /></label>
        <label className="span2">Plano de rollback<textarea rows={3} value={f.plano_rollback} onChange={e => setF({ ...f, plano_rollback: e.target.value })} /></label>
        <label className="span2">Checklist de migração<textarea rows={3} value={f.checklist_migracao} onChange={e => setF({ ...f, checklist_migracao: e.target.value })} /></label>
      </div>
      <div className="botoes"><button onClick={() => setF(null)}>Cancelar</button><button className="primario" onClick={async () => {
        const ok = await executar(() => api(`${B}/releases`, { method: 'POST', body: { ...f, checklist_migracao: textoOuNulo(f.checklist_migracao),
          data_implantacao: f.data_implantacao || null, item_ids: marcados } }).then(setRes))
        if (ok) { setF(null); setMarcados([]) }
      }}>Criar release</button></div>
    </Modal>}
  </>
}

// ---- painel gerencial ----------------------------------------------------------------------------------------------------

export function PainelTI() {
  const [dias, setDias] = useState(30)
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${B}/painel/gerencial?dias=${dias}`).then(setD).catch(e => setErro(e.message)) }, [dias])
  const ord = (o: Record<string, number>) => Object.entries(o ?? {}).map(([nome, valor]) => ({ nome, valor })).sort((a, b) => b.valor - a.valor)
  return <>
    <div className="topo"><h1>Painel gerencial</h1>
      <label className="ti-inline">Período<select value={dias} onChange={e => setDias(Number(e.target.value))}>
        {[7, 30, 90, 180, 365].map(n => <option key={n} value={n}>últimos {n} dias</option>)}</select></label></div>
    {erro && <div className="erro">{erro}</div>}
    {d && <>
      <div className="cards">
        <Kpi rotulo="Recebidas no mês" valor={d.recebidas_no_mes} />
        <Kpi rotulo="Aguardando triagem" valor={d.aguardando_triagem} detalhe={d.aguardando_gestor ? `${d.aguardando_gestor} com o gestor da área` : undefined} />
        <Kpi rotulo="Projetos em execução" valor={d.projetos_em_execucao} />
        <Kpi rotulo="Demandas atrasadas" valor={d.demandas_atrasadas} alerta={d.demandas_atrasadas > 0} />
        <Kpi rotulo="Entregas no mês" valor={d.entregas_concluidas_mes} />
        <Kpi rotulo="SLA 1ª resposta" valor={pct(d.sla_primeira_resposta_pct)} detalhe={d.primeira_resposta_horas != null ? `média ${dec(d.primeira_resposta_horas)} h` : undefined} />
        <Kpi rotulo="SLA solução" valor={pct(d.sla_solucao_pct)} />
        <Kpi rotulo="Entregas no prazo" valor={pct(d.entregas_no_prazo_pct)} />
        <Kpi rotulo="Lead time" valor={d.lead_time_dias != null ? `${dec(d.lead_time_dias)} d` : '—'} detalhe="da abertura à implantação" />
        <Kpi rotulo="Cycle time" valor={d.cycle_time_dias != null ? `${dec(d.cycle_time_dias)} d` : '—'} detalhe="do início à publicação" />
        <Kpi rotulo="Reabertura" valor={pct(d.taxa_reabertura_pct)} />
        <Kpi rotulo="Bugs pós-implantação" valor={d.bugs_pos_implantacao} alerta={d.bugs_pos_implantacao > 0} />
        <Kpi rotulo="Capacidade usada" valor={pct(d.capacidade_uso_pct)} detalhe={`${dec(d.capacidade_realizada_horas)} de ${dec(d.capacidade_planejada_horas)} h`} />
        <Kpi rotulo="Idade média do backlog" valor={d.idade_media_backlog_dias != null ? `${dec(d.idade_media_backlog_dias)} d` : '—'} />
        <Kpi rotulo="Satisfação" valor={d.satisfacao_media != null ? `${dec(d.satisfacao_media)} / 5` : '—'} detalhe={`${d.satisfacao_respostas} resposta(s)`} />
        <Kpi rotulo="Itens bloqueados" valor={d.bloqueados} alerta={d.bloqueados > 0} />
      </div>
      <div className="ti-duas">
        <div><h3>Demandas recebidas por mês</h3><Barras linhas={d.recebidas_por_mes.map((x: any) => ({ nome: x.mes, valor: x.quantidade }))} rotulo={MES_CURTO} /></div>
        <div><h3>Por departamento ({dias} dias)</h3><Barras linhas={ord(d.por_departamento)} /></div>
        <div><h3>Abertas por tipo</h3><Barras linhas={ord(d.por_tipo)} /></div>
        <div><h3>Abertas por prioridade</h3><Barras linhas={['EXTRA_ALTO', 'ALTO', 'MEDIO', 'BAIXO', 'SEM_CLASSIFICACAO'].filter(k => d.por_prioridade[k])
          .map(k => ({ nome: k, valor: d.por_prioridade[k] }))} rotulo={k => PRIORIDADE[k] ?? 'Sem classificação'} /></div>
        <div><h3>Abertas por situação</h3><Barras linhas={ord(d.por_status)} rotulo={k => SITUACAO[k] ?? k} /></div>
        <div><h3>Entregas por pessoa (pontos)</h3><Barras linhas={d.entregas_por_pessoa.map((x: any) => ({ nome: x.pessoa ?? '—', valor: x.pontos }))} /></div>
      </div>
      <h3>Criticidade × urgência (abertas)</h3>
      <div className="tabela"><table><thead><tr><th>Criticidade \ urgência</th>{Object.keys(URGENCIA).map(u => <th key={u} className="num">{URGENCIA[u]}</th>)}</tr></thead><tbody>
        {Object.keys(CRITICIDADE).map(c => <tr key={c}><td>{CRITICIDADE[c]}</td>{Object.keys(URGENCIA).map(u =>
          <td key={u} className="num">{d.matriz_criticidade_urgencia?.[c]?.[u] || ''}</td>)}</tr>)}</tbody></table></div>
      <h3>Projetos</h3>
      <div className="tabela"><table><thead><tr><th>Projeto</th><th>Situação</th><th className="num">Itens</th><th className="num">Pontos publicados</th>
        <th className="num">Bloqueados</th><th>Previsão</th><th className="num">Horas</th></tr></thead><tbody>
        {d.projetos.map((p: any) => <tr key={p.id}><td><Link to={`/ti/projetos/${p.id}`}>{p.codigo} — {p.nome}</Link></td><td><Situacao s={p.status} /></td>
          <td className="num">{p.publicados} / {p.itens}</td><td className="num">{p.pontos_publicados} / {p.pontos} ({pct(p.percentual)})</td>
          <td className={`num${p.bloqueados ? ' vencido' : ''}`}>{p.bloqueados || ''}</td><td className={p.atrasado ? 'vencido' : ''}>{dataBR(p.previsao_fim) || '—'}</td>
          <td className="num">{dec(p.horas_apontadas)}{p.orcamento_horas ? ` / ${p.orcamento_horas}` : ''}</td></tr>)}</tbody></table></div>
      {d.atrasadas.length > 0 && <><h3>Demandas atrasadas</h3><ul>{d.atrasadas.map((x: any) =>
        <li key={x.id}><Link to={`/ti/demandas/${x.id}`}>{x.numero} — {x.titulo}</Link> <Situacao s={x.status} /> · prazo {dataBR(x.prazo)}</li>)}</ul></>}
    </>}
  </>
}

// ---- configuração -------------------------------------------------------------------------------------------------------

export function ConfiguracaoTI() {
  const { pode } = useAuth()
  const [d, setD] = useState<any>(null)
  const [cfg, setCfg] = useState<any>(null)
  const [tipo, setTipo] = useState<any>(null)
  const [sla, setSla] = useState<any>(null)
  const carregar = useCallback(() => {
    api(`${B}/configuracao`).then(x => { setD(x); setCfg({ ...x.configuracao }) }).catch(e => setErro(e.message))
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const { executar, setErro, Mensagens } = useAcao(carregar)
  useEffect(carregar, [carregar])
  if (!d || !cfg) return <><h1>Configuração</h1><Mensagens /></>
  const alterar = pode('TIP_CONFIG', 'alterar')
  const n = (k: string, v: string) => setCfg({ ...cfg, [k]: Number(v) })
  const salvarCfg = () => executar(() => api(`${B}/configuracao`, { method: 'PUT', body: {
    proporcao_extra_alto: cfg.proporcao_extra_alto, proporcao_alto: cfg.proporcao_alto, proporcao_medio: cfg.proporcao_medio, proporcao_baixo: cfg.proporcao_baixo,
    envelhecimento_dias: cfg.envelhecimento_dias, wip_padrao: Object.fromEntries(Object.entries(cfg.wip_padrao ?? {}).filter(([, v]) => v != null && v !== '')),
    sprint_max_dias: cfg.sprint_max_dias, dias_verificacao_pos: cfg.dias_verificacao_pos, definicao_pronto: cfg.definicao_pronto ?? '' } }), 'Configuração salva.')
  return <>
    <div className="topo"><h1>Configuração do setor</h1></div>
    <Mensagens />
    <h2>Política de capacidade</h2>
    <p className="muted">Proporção do backlog equilibrado por nível (PDF: 1 · 2 · 1 · 3) e envelhecimento para nenhum pedido ficar esquecido.</p>
    <div className="form">
      <label>Extra alto<input type="number" min={0} max={20} disabled={!alterar} value={cfg.proporcao_extra_alto} onChange={e => n('proporcao_extra_alto', e.target.value)} /></label>
      <label>Alto<input type="number" min={0} max={20} disabled={!alterar} value={cfg.proporcao_alto} onChange={e => n('proporcao_alto', e.target.value)} /></label>
      <label>Médio<input type="number" min={0} max={20} disabled={!alterar} value={cfg.proporcao_medio} onChange={e => n('proporcao_medio', e.target.value)} /></label>
      <label>Baixo<input type="number" min={0} max={20} disabled={!alterar} value={cfg.proporcao_baixo} onChange={e => n('proporcao_baixo', e.target.value)} /></label>
      <label>Sobe um nível a cada (dias)<input type="number" min={0} max={365} disabled={!alterar} value={cfg.envelhecimento_dias} onChange={e => n('envelhecimento_dias', e.target.value)} /></label>
      <label>Sprint de até (dias)<input type="number" min={7} max={31} disabled={!alterar} value={cfg.sprint_max_dias} onChange={e => n('sprint_max_dias', e.target.value)} /></label>
      <label>Confirmar a entrega em (dias)<input type="number" min={1} max={90} disabled={!alterar} value={cfg.dias_verificacao_pos} onChange={e => n('dias_verificacao_pos', e.target.value)} /></label>
    </div>
    <h3>Limite de WIP padrão por coluna</h3>
    <div className="form">{d.colunas.map((c: string) => <label key={c}>{SITUACAO[c]}<input type="number" min={0} max={99} disabled={!alterar}
      value={cfg.wip_padrao?.[c] ?? ''} onChange={e => setCfg({ ...cfg, wip_padrao: { ...cfg.wip_padrao, [c]: e.target.value === '' ? null : Number(e.target.value) } })} /></label>)}</div>
    <h3>Definição de Pronto padrão</h3>
    <textarea rows={6} style={{ width: '100%' }} disabled={!alterar} value={cfg.definicao_pronto ?? ''} onChange={e => setCfg({ ...cfg, definicao_pronto: e.target.value })} />
    <p className="muted">Um critério por linha. Cada projeto pode ter a sua.</p>
    {alterar && <div className="botoes"><button className="primario" onClick={salvarCfg}>Salvar política</button></div>}
    <h2>Tipos de demanda</h2>
    <div className="tabela"><table><thead><tr><th>Código</th><th>Tipo</th><th>Fluxo</th><th>Regras</th><th>Ativo</th><th /></tr></thead><tbody>
      {d.tipos.map((t: any) => <tr key={t.id}><td>{t.codigo}</td><td>{t.nome}<div className="muted">{t.ajuda}</div></td><td>{t.fluxo}</td>
        <td className="muted">{[t.restrito && 'restrito', t.exige_gestor_area && 'gestor da área aprova', t.aprovacao_automatica && `aprovação automática até ${CRITICIDADE[t.criticidade_max_automatica]?.toLowerCase()}`,
          t.gera_incidente && 'gera incidente'].filter(Boolean).join(' · ') || '—'}</td><td>{t.ativo ? 'Sim' : 'Não'}</td>
        <td>{alterar && <button className="link" onClick={() => setTipo({ ...t })}>editar</button>}</td></tr>)}
    </tbody></table></div>
    {alterar && <div className="botoes"><button onClick={() => setTipo({ codigo: '', nome: '', ajuda: '', fluxo: 'SCRUM', restrito: false, exige_gestor_area: false,
      aprovacao_automatica: false, criticidade_max_automatica: 'MEDIA', gera_incidente: false, ativo: true, ordem: d.tipos.length + 1 })}>Novo tipo</button></div>}
    <h2>Acordos de nível de serviço (SLA)</h2>
    <div className="tabela"><table><thead><tr><th>Tipo</th><th>Criticidade</th><th className="num">1ª resposta (h)</th><th className="num">Solução (h)</th><th /></tr></thead><tbody>
      {d.sla.map((s: any) => <tr key={s.id}><td>{s.tipo_codigo ?? 'Todos (regra geral)'}</td><td>{CRITICIDADE[s.criticidade]}</td><td className="num">{s.primeira_resposta_horas}</td>
        <td className="num">{s.solucao_horas ?? 'assumida na triagem'}</td><td>{alterar && <><button className="link" onClick={() => setSla({ ...s })}>editar</button>
          {s.tipo_codigo && <> · <button className="link" onClick={async () => { if (await confirmar('Excluir esta regra de SLA?')) executar(() => api(`${B}/sla/${s.id}`, { method: 'DELETE' })) }}>excluir</button></>}</>}</td></tr>)}
    </tbody></table></div>
    {alterar && <div className="botoes"><button onClick={() => setSla({ tipo_codigo: '', criticidade: 'MEDIA', primeira_resposta_horas: 8, solucao_horas: '' })}>Nova regra de SLA</button></div>}
    <h2>Perfis do setor</h2>
    <p className="muted">Perfis prontos para atribuir em Segurança → Perfis. Cada um libera só o necessário.</p>
    <div className="tabela"><table><thead><tr><th>Perfil</th><th>Permissões</th></tr></thead><tbody>
      {d.papeis.map((p: any) => <tr key={p.codigo}><td><b>{p.codigo}</b><div className="muted">{p.nome}</div></td>
        <td className="muted">{Object.entries(p.permissoes).map(([r, a]: any) => `${r.replace('TIP_', '').toLowerCase()}: ${a.join(', ')}`).join(' · ')}</td></tr>)}
    </tbody></table></div>
    {tipo && <Modal titulo={tipo.id ? `Tipo ${tipo.codigo}` : 'Novo tipo de demanda'} onFechar={() => setTipo(null)}>
      <div className="form">
        <label>Código<input value={tipo.codigo} disabled={!!tipo.id} onChange={e => setTipo({ ...tipo, codigo: e.target.value.toUpperCase() })} /></label>
        <label>Fluxo<select value={tipo.fluxo} onChange={e => setTipo({ ...tipo, fluxo: e.target.value })}><option value="SCRUM">Scrum (projeto)</option>
          <option value="KANBAN">Kanban (contínuo)</option><option value="EMERGENCIAL">Emergencial</option></select></label>
        <label className="span2">Nome<input value={tipo.nome} onChange={e => setTipo({ ...tipo, nome: e.target.value })} /></label>
        <label className="span2">Ajuda para quem pede<input value={tipo.ajuda ?? ''} maxLength={300} onChange={e => setTipo({ ...tipo, ajuda: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={tipo.restrito} onChange={e => setTipo({ ...tipo, restrito: e.target.checked })} /> Restrito (só quem pode abrir restrito)</label>
        <label className="check"><input type="checkbox" checked={tipo.exige_gestor_area} onChange={e => setTipo({ ...tipo, exige_gestor_area: e.target.checked })} /> Passa pelo gestor da área</label>
        <label className="check"><input type="checkbox" checked={tipo.aprovacao_automatica} onChange={e => setTipo({ ...tipo, aprovacao_automatica: e.target.checked })} /> Aprovação automática</label>
        {tipo.aprovacao_automatica && <label>Até a criticidade<select value={tipo.criticidade_max_automatica} onChange={e => setTipo({ ...tipo, criticidade_max_automatica: e.target.value })}>
          {Object.entries(CRITICIDADE).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>}
        <label className="check"><input type="checkbox" checked={tipo.gera_incidente} onChange={e => setTipo({ ...tipo, gera_incidente: e.target.checked })} /> Abre incidente no ITSM</label>
        <label className="check"><input type="checkbox" checked={tipo.ativo} onChange={e => setTipo({ ...tipo, ativo: e.target.checked })} /> Ativo</label>
        <label>Ordem<input type="number" min={0} value={tipo.ordem} onChange={e => setTipo({ ...tipo, ordem: Number(e.target.value) })} /></label>
      </div>
      <div className="botoes"><button onClick={() => setTipo(null)}>Cancelar</button><button className="primario" onClick={async () => {
        const corpo = { codigo: tipo.codigo, nome: tipo.nome, ajuda: textoOuNulo(tipo.ajuda), fluxo: tipo.fluxo, restrito: tipo.restrito, exige_gestor_area: tipo.exige_gestor_area,
          aprovacao_automatica: tipo.aprovacao_automatica, criticidade_max_automatica: tipo.criticidade_max_automatica, gera_incidente: tipo.gera_incidente, ativo: tipo.ativo, ordem: tipo.ordem }
        if (await executar(() => api(tipo.id ? `${B}/tipos/${tipo.id}` : `${B}/tipos`, { method: tipo.id ? 'PUT' : 'POST', body: corpo }), 'Tipo salvo.')) setTipo(null)
      }}>Salvar</button></div>
    </Modal>}
    {sla && <Modal titulo="Regra de SLA" onFechar={() => setSla(null)} estreito>
      <div className="form">
        <label className="span2">Tipo<select value={sla.tipo_codigo ?? ''} onChange={e => setSla({ ...sla, tipo_codigo: e.target.value })}>
          <option value="">Todos (regra geral)</option>{d.tipos.map((t: any) => <option key={t.codigo} value={t.codigo}>{t.nome}</option>)}</select></label>
        <label className="span2">Criticidade<select value={sla.criticidade} onChange={e => setSla({ ...sla, criticidade: e.target.value })}>
          {Object.entries(CRITICIDADE).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
        <label>1ª resposta (horas)<input type="number" min={1} value={sla.primeira_resposta_horas} onChange={e => setSla({ ...sla, primeira_resposta_horas: Number(e.target.value) })} /></label>
        <label>Solução (horas)<input type="number" min={1} value={sla.solucao_horas ?? ''} placeholder="assumida na triagem" onChange={e => setSla({ ...sla, solucao_horas: e.target.value })} /></label>
      </div>
      <div className="botoes"><button onClick={() => setSla(null)}>Cancelar</button><button className="primario" onClick={async () => {
        const corpo = { tipo_codigo: sla.tipo_codigo || null, criticidade: sla.criticidade, primeira_resposta_horas: sla.primeira_resposta_horas, solucao_horas: idOuNulo(sla.solucao_horas) }
        if (await executar(() => api(sla.id ? `${B}/sla/${sla.id}` : `${B}/sla`, { method: sla.id ? 'PUT' : 'POST', body: corpo }), 'Regra salva.')) setSla(null)
      }}>Salvar</button></div>
    </Modal>}
  </>
}
