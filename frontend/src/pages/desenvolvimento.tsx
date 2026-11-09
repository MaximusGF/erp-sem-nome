import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, baixar, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** RH — Competências e PDI (v5/v6 14-04 e 14-05) e requisitos de competência dos projetos (F01). */
const D = '/desenvolvimento'

const ROTULO_STATUS: Record<string, string> = {
  RASCUNHO: 'Rascunho', PROPOSTO: 'Proposto', PACTUADO: 'Pactuado', EM_ANDAMENTO: 'Em andamento', SUSPENSO: 'Suspenso',
  EM_REVISAO: 'Em revisão (avaliação)', CONCLUIDO: 'Concluído', REPLANEJADO: 'Replanejado', CANCELADO: 'Cancelado',
}
const METODO: Record<string, string> = {
  OBSERVACAO_PRATICA: 'Observação prática', PROVA_PRATICA: 'Prova prática', ENTREVISTA_TECNICA: 'Entrevista técnica',
  PORTFOLIO: 'Portfólio', CERTIFICACAO_EXTERNA: 'Certificação externa', AVALIACAO_360: 'Avaliação 360°',
}
const TIPO_ACAO: Record<string, string> = {
  CURSO: 'Curso', MENTORIA: 'Mentoria', PROJETO: 'Projeto', ON_THE_JOB: 'Na prática (on the job)', LEITURA: 'Leitura', OUTRO: 'Outro',
}
const Status = ({ s }: { s: string }) => <span title={ROTULO_STATUS[s] ?? s}><Situacao s={s} /></span>

function useCarga<T>(rota: string | null) {
  const [dados, setDados] = useState<T | null>(null)
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => {
    if (!rota) return
    api<T>(rota).then(d => { setDados(d); setErro('') }).catch(e => setErro(e.message))
  }, [rota])
  useEffect(() => { recarregar() }, [recarregar])
  return { dados, erro, recarregar, setErro }
}

const Avisos = ({ erro, ok }: { erro?: string; ok?: string }) => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}</>

// ---- painel do RH -------------------------------------------------------------------------------------------

export function PainelDesenvolvimento() {
  const painel = useCarga<any>(`${D}/painel`)
  const lacunas = useCarga<any[]>(`${D}/lacunas`)
  const p = painel.dados
  return (
    <>
      <div className="topo"><h1>Desenvolvimento de pessoas</h1>
        <div className="botoes"><Link className="botao" to="/rh/pdi">PDIs</Link><Link className="botao" to="/rh/competencias">Competências</Link></div></div>
      <Avisos erro={painel.erro || lacunas.erro} />
      {p && <div className="cards">
        <Kpi rotulo="PDIs" valor={p.total} />
        <Kpi rotulo="Em andamento" valor={p.por_status.EM_ANDAMENTO ?? 0} />
        <Kpi rotulo="Aguardando avaliação" valor={p.aguardando_avaliacao} alerta={p.aguardando_avaliacao > 0} />
        <Kpi rotulo="PDIs atrasados" valor={p.atrasados} alerta={p.atrasados > 0} />
        <Kpi rotulo="Ações vencidas" valor={p.acoes_vencidas} alerta={p.acoes_vencidas > 0} />
        <Kpi rotulo="Taxa de conclusão" valor={p.taxa_conclusao == null ? '—' : `${p.taxa_conclusao}%`} />
        <Kpi rotulo="Lacunas no perfil do cargo" valor={p.lacunas} alerta={p.lacunas > 0} />
        <Kpi rotulo="Pedidos de projetos abertos" valor={p.requisitos_abertos} />
      </div>}
      <h2>Lacunas: perfil do cargo × competência comprovada</h2>
      <p className="muted">Só conta nível comprovado por avaliação ou certificação válida. Curso concluído não entra aqui.</p>
      <table>
        <thead><tr><th>Funcionário</th><th>Cargo</th><th>Competência</th><th>Comprovado</th><th>Esperado</th><th>PDI aberto</th></tr></thead>
        <tbody>{(lacunas.dados ?? []).map(l => <tr key={`${l.funcionario_id}-${l.competencia_id}`}>
          <td>{l.funcionario}</td><td>{l.cargo}</td><td>{l.competencia}</td><td>{l.nivel_comprovado || '—'}</td><td>{l.nivel_esperado}</td>
          <td>{l.pdi ?? <span className="muted">nenhum</span>}</td></tr>)}
          {lacunas.dados?.length === 0 && <tr><td colSpan={6} className="vazio">Nenhuma lacuna (ou nenhum cargo com perfil de competências).</td></tr>}</tbody>
      </table>
    </>
  )
}

// ---- competências: catálogo, escalas, perfil do cargo e proficiências ----------------------------------------

export function Competencias() {
  const [aba, setAba] = useState('Catálogo')
  const ABAS = ['Catálogo', 'Escalas', 'Perfil do cargo', 'Proficiências']
  return (
    <>
      <div className="topo"><h1>Competências</h1></div>
      <div className="abas">{ABAS.map(a => <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>{a}</button>)}</div>
      {aba === 'Catálogo' && <Catalogo />}
      {aba === 'Escalas' && <Escalas />}
      {aba === 'Perfil do cargo' && <PerfilCargo />}
      {aba === 'Proficiências' && <Proficiencias />}
    </>
  )
}

function Catalogo() {
  const { pode } = useAuth()
  const lista = useCarga<any[]>(`${D}/competencias`)
  const escalas = useCarga<any[]>(`${D}/escalas`)
  const [edit, setEdit] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const vigentes = (escalas.dados ?? []).filter(e => e.status === 'VIGENTE')
  const salvar = async () => {
    try {
      setErro('')
      const corpo = { ...edit, validade_meses: Number(edit.validade_meses) || null,
        indicadores: edit.indicadores.filter((i: any) => i.comportamento?.trim()) }
      await api(edit.id ? `${D}/competencias/${edit.id}` : `${D}/competencias`, { method: edit.id ? 'PUT' : 'POST', body: corpo })
      setEdit(null); lista.recarregar()
    } catch (e: any) { setErro(e.message) }
  }
  const status = async (c: any) => {
    try { await api(`${D}/competencias/${c.id}/status`, { body: { ativa: c.status !== 'ATIVA', versao: c.versao } }); lista.recarregar() }
    catch (e: any) { lista.setErro(e.message) }
  }
  const niveisDe = (codigo: string) => vigentes.find(e => e.codigo === codigo)?.niveis ?? []
  return (
    <>
      <Avisos erro={lista.erro} />
      {pode('RH_COMPETENCIAS', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setEdit({
        codigo: '', nome: '', categoria: 'TECNICA', descricao: '', escala_codigo: vigentes[0]?.codigo ?? 'PADRAO', publicavel: true,
        validade_meses: '', indicadores: [] })}>Nova competência</button></div>}
      <table>
        <thead><tr><th>Código</th><th>Competência</th><th>Categoria</th><th>Escala</th><th>Publicável a projetos</th><th>Validade</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(c => <tr key={c.id}>
          <td>{c.codigo}</td><td><strong>{c.nome}</strong><div className="muted">{c.descricao}</div></td><td>{rotuloCodigo(c.categoria)}</td>
          <td>{c.escala_codigo}</td><td>{c.publicavel ? 'Sim' : 'Não (confidencial)'}</td><td>{c.validade_meses ? `${c.validade_meses} meses` : '—'}</td>
          <td><Situacao s={c.status} /></td>
          <td className="acoes">{pode('RH_COMPETENCIAS', 'alterar') && <>
            <button onClick={() => setEdit({ ...c, validade_meses: c.validade_meses ?? '' })}>Editar</button>
            <button onClick={() => status(c)}>{c.status === 'ATIVA' ? 'Inativar' : 'Reativar'}</button></>}</td></tr>)}</tbody>
      </table>
      {edit && <Modal titulo={edit.id ? `Competência ${edit.codigo}` : 'Nova competência'} onFechar={() => setEdit(null)} largo>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span1">Código *<input value={edit.codigo} onChange={e => setEdit({ ...edit, codigo: e.target.value })} /></label>
          <label className="span3">Nome *<input value={edit.nome} onChange={e => setEdit({ ...edit, nome: e.target.value })} /></label>
          <label className="span1">Categoria<select value={edit.categoria} onChange={e => setEdit({ ...edit, categoria: e.target.value })}>
            {['TECNICA', 'COMPORTAMENTAL', 'GESTAO', 'NORMATIVA'].map(c => <option key={c} value={c}>{rotuloCodigo(c)}</option>)}</select></label>
          <label className="span1">Escala<select value={edit.escala_codigo} onChange={e => setEdit({ ...edit, escala_codigo: e.target.value })}>
            {vigentes.map(e => <option key={e.codigo} value={e.codigo}>{e.codigo} v{e.versao}</option>)}</select></label>
          <label className="span1">Validade (meses)<input type="number" min={1} value={edit.validade_meses} onChange={e => setEdit({ ...edit, validade_meses: e.target.value })} /></label>
          <label className="check span1"><input type="checkbox" checked={edit.publicavel} onChange={e => setEdit({ ...edit, publicavel: e.target.checked })} />Publicável a projetos</label>
          <label className="span4">Descrição *<textarea rows={2} value={edit.descricao} onChange={e => setEdit({ ...edit, descricao: e.target.value })} /></label>
        </div>
        <h3>Comportamento observável por nível</h3>
        <div className="form">{niveisDe(edit.escala_codigo).map((n: any) => {
          const atual = edit.indicadores.find((i: any) => i.nivel === n.nivel)?.comportamento ?? ''
          return <label key={n.nivel} className="span4">{n.nivel} — {n.nome}<input value={atual} placeholder={n.descricao}
            onChange={e => setEdit({ ...edit, indicadores: [...edit.indicadores.filter((i: any) => i.nivel !== n.nivel), { nivel: n.nivel, comportamento: e.target.value }] })} /></label>
        })}</div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

function Escalas() {
  const { pode } = useAuth()
  const lista = useCarga<any[]>(`${D}/escalas`)
  const [nova, setNova] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const exec = async (fn: () => Promise<unknown>) => { try { setErro(''); await fn(); lista.recarregar() } catch (e: any) { setErro(e.message) } }
  return (
    <>
      <Avisos erro={erro || lista.erro} />
      <p className="muted">Publicar uma versão nova substitui a vigente; as avaliações antigas continuam ligadas à versão que usaram.</p>
      {pode('RH_COMPETENCIAS', 'incluir') && <div className="botoes"><button className="primario" onClick={() => {
        const base = (lista.dados ?? []).find(e => e.status === 'VIGENTE')
        setNova({ codigo: base?.codigo ?? 'PADRAO', nome: base?.nome ?? '', niveis: base?.niveis.map((n: any) => ({ ...n })) ?? [] })
      }}>Nova versão de escala</button></div>}
      <table>
        <thead><tr><th>Escala</th><th>Versão</th><th>Níveis</th><th>Vigência</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(e => <tr key={e.id}>
          <td>{e.codigo} — {e.nome}</td><td>v{e.versao}</td><td>{e.niveis.map((n: any) => `${n.nivel} ${n.nome}`).join(' · ')}</td>
          <td>{e.vigencia_inicio ? dataBR(e.vigencia_inicio) : '—'}</td><td><Situacao s={e.status} /></td>
          <td className="acoes">{e.status === 'RASCUNHO' && <>
            {pode('RH_COMPETENCIAS', 'publicar') && <button className="primario" onClick={() => exec(() => api(`${D}/escalas/${e.id}/publicar`, { body: {} }))}>Publicar</button>}
            {pode('RH_COMPETENCIAS', 'alterar') && <button className="perigo" onClick={() => exec(() => api(`${D}/escalas/${e.id}`, { method: 'DELETE' }))}>Descartar</button>}</>}</td></tr>)}</tbody>
      </table>
      {nova && <Modal titulo="Nova versão de escala" onFechar={() => setNova(null)} largo>
        <div className="form">
          <label className="span1">Código<input value={nova.codigo} onChange={e => setNova({ ...nova, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={nova.nome} onChange={e => setNova({ ...nova, nome: e.target.value })} /></label>
          {nova.niveis.map((n: any, i: number) => <div key={i} className="span4 linha-form">
            <strong>{i + 1}</strong>
            <input placeholder="Nome do nível" value={n.nome} onChange={e => setNova({ ...nova, niveis: nova.niveis.map((x: any, j: number) => j === i ? { ...x, nome: e.target.value } : x) })} />
            <input placeholder="Descrição" value={n.descricao} onChange={e => setNova({ ...nova, niveis: nova.niveis.map((x: any, j: number) => j === i ? { ...x, descricao: e.target.value } : x) })} />
          </div>)}
        </div>
        <div className="botoes">
          <button onClick={() => setNova({ ...nova, niveis: [...nova.niveis, { nome: '', descricao: '' }] })}>+ Nível</button>
          {nova.niveis.length > 2 && <button onClick={() => setNova({ ...nova, niveis: nova.niveis.slice(0, -1) })}>− Último nível</button>}
          <button className="primario" onClick={() => exec(async () => {
            await api(`${D}/escalas`, { body: { ...nova, niveis: nova.niveis.map((n: any, i: number) => ({ ...n, nivel: i + 1 })) } }); setNova(null)
          })}>Salvar rascunho</button></div>
      </Modal>}
    </>
  )
}

function PerfilCargo() {
  const { pode } = useAuth()
  const cargos = useCarga<any[]>('/folha/cargos')
  const comps = useCarga<any[]>(`${D}/competencias?status=ATIVA`)
  const [cargo, setCargo] = useState<number | null>(null)
  const [itens, setItens] = useState<any[]>([])
  const [msg, setMsg] = useState({ erro: '', ok: '' })
  useEffect(() => {
    if (cargo) api<any[]>(`${D}/cargos/${cargo}/competencias`).then(setItens).catch(e => setMsg({ erro: e.message, ok: '' }))
  }, [cargo])
  const salvar = async () => {
    try { setItens(await api(`${D}/cargos/${cargo}/competencias`, { method: 'PUT', body: { itens } })); setMsg({ erro: '', ok: 'Perfil do cargo salvo.' }) }
    catch (e: any) { setMsg({ erro: e.message, ok: '' }) }
  }
  return (
    <>
      <Avisos {...msg} />
      <div className="filtros"><label>Cargo<select value={cargo ?? ''} onChange={e => setCargo(Number(e.target.value) || null)}>
        <option value="">Escolha…</option>{(cargos.dados ?? []).map(c => <option key={c.id} value={c.id}>{c.codigo} — {c.descricao}</option>)}</select></label></div>
      {cargo && <>
        <table>
          <thead><tr><th>Competência</th><th>Nível esperado</th><th></th></tr></thead>
          <tbody>{itens.map((it, i) => <tr key={i}>
            <td><select value={it.competencia_id} onChange={e => setItens(itens.map((x, j) => j === i ? { ...x, competencia_id: Number(e.target.value) } : x))}>
              {(comps.dados ?? []).map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></td>
            <td><input type="number" min={1} max={10} value={it.nivel_esperado} onChange={e => setItens(itens.map((x, j) => j === i ? { ...x, nivel_esperado: Number(e.target.value) } : x))} /></td>
            <td><button className="perigo" onClick={() => setItens(itens.filter((_, j) => j !== i))}>Remover</button></td></tr>)}</tbody>
        </table>
        {pode('RH_COMPETENCIAS', 'alterar') && <div className="botoes">
          <button disabled={!comps.dados?.length} onClick={() => setItens([...itens, { competencia_id: comps.dados![0].id, nivel_esperado: 3 }])}>+ Competência</button>
          <button className="primario" onClick={salvar}>Salvar perfil</button></div>}
      </>}
    </>
  )
}

function Proficiencias() {
  const { pode } = useAuth()
  const [historico, setHistorico] = useState(false)
  const lista = useCarga<any[]>(`${D}/proficiencias?historico=${historico}`)
  const ref = useCarga<any>(pode('RH_PDI') ? `${D}/referencias` : null)
  const comps = useCarga<any[]>(`${D}/competencias?status=ATIVA`)
  const [nova, setNova] = useState<any | null>(null)
  const [revogar, setRevogar] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const exec = async (fn: () => Promise<unknown>) => { try { setErro(''); await fn(); lista.recarregar() } catch (e: any) { setErro(e.message) } }
  return (
    <>
      <Avisos erro={erro || lista.erro} />
      <div className="filtros">
        <label className="check"><input type="checkbox" checked={historico} onChange={e => setHistorico(e.target.checked)} />Mostrar histórico (substituídas e revogadas)</label>
        {pode('RH_PROFICIENCIAS', 'incluir') && <button className="primario" onClick={() => setNova({ funcionario_id: '', competencia_id: '', nivel: 3,
          origem: 'CERTIFICACAO', metodo: 'CERTIFICACAO_EXTERNA', evidencias: '', data: hoje() })}>Registrar comprovação</button>}
      </div>
      <table>
        <thead><tr><th>Funcionário</th><th>Competência</th><th>Nível</th><th>Escala</th><th>Origem / método</th><th>Avaliador</th><th>Validada</th><th>Validade</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(p => <tr key={p.id}>
          <td>{p.funcionario}</td><td>{p.competencia}</td><td>{p.nivel}</td><td>{p.escala}</td>
          <td>{rotuloCodigo(p.origem)} · {METODO[p.metodo] ?? p.metodo}<div className="muted">{p.evidencias}</div></td><td>{p.avaliador}</td>
          <td>{dataBR(p.validada_em)}</td><td>{p.validade ? dataBR(p.validade) : '—'}</td><td><Situacao s={p.status} />{p.motivo_revogacao && <div className="muted">{p.motivo_revogacao}</div>}</td>
          <td>{p.status === 'VALIDA' && pode('RH_PROFICIENCIAS', 'revogar') && <button className="perigo" onClick={() => setRevogar({ id: p.id, motivo: '' })}>Revogar</button>}</td></tr>)}</tbody>
      </table>
      {nova && <Modal titulo="Comprovação de competência fora do PDI" onFechar={() => setNova(null)} largo>
        <p className="muted">Para nível inicial, certificação externa ou avaliação de desempenho. Exige método e evidência; você fica registrado como avaliador.</p>
        <div className="form">
          <label className="span2">Funcionário<select value={nova.funcionario_id} onChange={e => setNova({ ...nova, funcionario_id: Number(e.target.value) })}>
            <option value="">—</option>{(ref.dados?.funcionarios ?? []).map((f: any) => <option key={f.id} value={f.id}>{f.nome}</option>)}</select></label>
          <label className="span2">Competência<select value={nova.competencia_id} onChange={e => setNova({ ...nova, competencia_id: Number(e.target.value) })}>
            <option value="">—</option>{(comps.dados ?? []).map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
          <label className="span1">Nível<input type="number" min={1} value={nova.nivel} onChange={e => setNova({ ...nova, nivel: Number(e.target.value) })} /></label>
          <label className="span1">Origem<select value={nova.origem} onChange={e => setNova({ ...nova, origem: e.target.value })}>
            <option value="INICIAL">Nível inicial</option><option value="CERTIFICACAO">Certificação</option><option value="DESEMPENHO">Avaliação de desempenho</option></select></label>
          <label className="span1">Método<select value={nova.metodo} onChange={e => setNova({ ...nova, metodo: e.target.value })}>
            {Object.entries(METODO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          <label className="span1">Data<input type="date" value={nova.data} onChange={e => setNova({ ...nova, data: e.target.value })} /></label>
          <label className="span4">Evidências (mínimo 20 caracteres)<textarea rows={3} value={nova.evidencias} onChange={e => setNova({ ...nova, evidencias: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => exec(async () => { await api(`${D}/proficiencias`, { body: nova }); setNova(null) })}>Registrar</button></div>
      </Modal>}
      {revogar && <Modal titulo="Revogar proficiência" onFechar={() => setRevogar(null)} estreito>
        <label>Motivo (mínimo 15 caracteres)<textarea rows={3} value={revogar.motivo} onChange={e => setRevogar({ ...revogar, motivo: e.target.value })} /></label>
        <div className="botoes"><button className="perigo" onClick={() => exec(async () => {
          await api(`${D}/proficiencias/${revogar.id}/revogar`, { body: { motivo: revogar.motivo } }); setRevogar(null) })}>Revogar</button></div>
      </Modal>}
    </>
  )
}

// ---- PDI: lista, ciclos e formulário --------------------------------------------------------------------------

export function ListaPDI() {
  const { pode } = useAuth()
  const navegar = useNavigate()
  const rh = pode('RH_PDI', 'ver_todos')
  const [escopo, setEscopo] = useState(rh ? 'todos' : 'meus')
  const [status, setStatus] = useState('')
  const lista = useCarga<any[]>(`${D}/pdis?escopo=${escopo}${status ? `&status=${status}` : ''}`)
  const [novo, setNovo] = useState(false)
  const [ciclos, setCiclos] = useState(false)
  const [lote, setLote] = useState(false)
  return (
    <>
      <div className="topo"><h1>PDI — Planos de desenvolvimento</h1>
        <div className="botoes">
          {pode('RH_PDI', 'incluir') && <><button onClick={() => setCiclos(true)}>Ciclos</button>
            {rh && <button onClick={() => setLote(true)}>Gerar em lote</button>}
            <button className="primario" onClick={() => setNovo(true)}>Novo PDI</button></>}</div></div>
      <p className="muted">Quem faz o quê: o RH define ciclos e competências e pode gerar os planos em lote; o gestor da área (vindo do organograma)
        completa as ações, revisa a proposta do colaborador e pactua; o colaborador propõe o próprio PDI em "Meu desenvolvimento", dá ciência e executa;
        um avaliador independente confirma o nível no fim.</p>
      <Avisos erro={lista.erro} />
      <div className="filtros">
        {rh && <label>Escopo<select value={escopo} onChange={e => setEscopo(e.target.value)}><option value="todos">Todos (RH)</option><option value="meus">Meus (gestor, colaborador, responsável)</option></select></label>}
        <label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>
          {Object.entries(ROTULO_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      </div>
      <TabelaPDI linhas={lista.dados ?? []} />
      {novo && <FormPDI fechar={() => setNovo(false)} salvo={p => navegar(`/rh/pdi/${p.id}`)} />}
      {ciclos && <Ciclos fechar={() => setCiclos(false)} />}
      {lote && <LotePDI fechar={() => { setLote(false); lista.recarregar() }} />}
    </>
  )
}

const ORIGEM: Record<string, string> = { COLABORADOR: 'proposta do colaborador', LOTE: 'gerado em lote', GESTOR: 'criado pelo gestor' }

function LotePDI({ fechar }: { fechar: () => void }) {
  const ref = useCarga<any>(`${D}/referencias`)
  const ciclos = useCarga<any[]>(`${D}/ciclos`)
  const comps = useCarga<any[]>(`${D}/competencias?status=ATIVA`)
  const [f, setF] = useState<any>({ ciclo_id: '', competencia_id: '', nivel_alvo: 3, objetivo: '', indicador: '', inicio: hoje(), fim: '',
    departamento_id: '', somente_lacuna: true })
  const [erro, setErro] = useState('')
  const [res, setRes] = useState<any | null>(null)
  const campo = (k: string, num = false) => ({ value: f[k] ?? '', onChange: (e: any) => setF({ ...f, [k]: num ? Number(e.target.value) || '' : e.target.value }) })
  const gerar = async () => {
    try { setErro(''); setRes(await api(`${D}/pdis/lote`, { body: { ...f, departamento_id: f.departamento_id || null } })) } catch (e: any) { setErro(e.message) }
  }
  return (
    <Modal titulo="Gerar PDIs em lote" onFechar={fechar} largo>
      <p className="muted">Cria um PDI em rascunho para cada pessoa ativa do departamento, com o gestor tirado do organograma. O gestor recebe o aviso
        para incluir as ações e propor ao colaborador. Quem já tem PDI aberto nesta competência ou já comprovou o nível fica de fora, com o motivo.</p>
      {erro && <div className="erro">{erro}</div>}
      {!res ? <>
        <div className="form">
          <label className="span2">Departamento *<select {...campo('departamento_id', true)}><option value="">—</option>
            {(ref.dados?.departamentos ?? []).map((d: any) => <option key={d.id} value={d.id}>{d.descricao}</option>)}</select></label>
          <label className="span1">Ciclo *<select {...campo('ciclo_id', true)}><option value="">—</option>
            {(ciclos.dados ?? []).filter(c => c.status === 'ABERTO').map(c => <option key={c.id} value={c.id}>{c.codigo}</option>)}</select></label>
          <label className="span1">Nível-alvo *<input type="number" min={1} {...campo('nivel_alvo', true)} /></label>
          <label className="span2">Competência *<select {...campo('competencia_id', true)}><option value="">—</option>
            {(comps.dados ?? []).map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
          <label className="span1">Início *<input type="date" {...campo('inicio')} /></label>
          <label className="span1">Fim *<input type="date" {...campo('fim')} /></label>
          <label className="span4">Objetivo *<textarea rows={2} {...campo('objetivo')} /></label>
          <label className="span4">Indicador de sucesso *<input {...campo('indicador')} /></label>
          <label className="span4 check"><input type="checkbox" checked={f.somente_lacuna} onChange={e => setF({ ...f, somente_lacuna: e.target.checked })} />
            Só quem ainda não comprovou o nível-alvo</label>
        </div>
        <div className="botoes"><button className="primario" onClick={gerar}>Gerar</button></div>
      </> : <>
        <div className="ok">{res.criados.length} PDI(s) criado(s) em rascunho.</div>
        {res.criados.length > 0 && <table><thead><tr><th>PDI</th><th>Colaborador</th><th>Gestor</th></tr></thead>
          <tbody>{res.criados.map((c: any) => <tr key={c.id}><td><Link to={`/rh/pdi/${c.id}`}>{c.numero}</Link></td><td>{c.nome}</td><td>{c.gestor}</td></tr>)}</tbody></table>}
        {res.ignorados.length > 0 && <><h3>Ficaram de fora</h3><table><thead><tr><th>Colaborador</th><th>Motivo</th></tr></thead>
          <tbody>{res.ignorados.map((c: any) => <tr key={c.funcionario_id}><td>{c.nome}</td><td>{c.motivo}</td></tr>)}</tbody></table></>}
        <div className="botoes"><button onClick={fechar}>Fechar</button></div>
      </>}
    </Modal>
  )
}

function TabelaPDI({ linhas }: { linhas: any[] }) {
  return (
    <table>
      <thead><tr><th>PDI</th><th>Colaborador</th><th>Competência</th><th>Nível atual → alvo</th><th>Gestor</th><th>Ciclo</th><th>Período</th><th>Ações</th><th>Situação</th></tr></thead>
      <tbody>{linhas.map(p => <tr key={p.id}>
        <td><Link to={`/rh/pdi/${p.id}`}>{p.numero}</Link>{p.revisao > 0 && <span className="muted"> rev. {p.revisao}</span>}
          {ORIGEM[p.origem] && <div className="muted">{ORIGEM[p.origem]}</div>}</td>
        <td>{p.funcionario}</td><td>{p.competencia}</td><td>{p.nivel_atual ?? '—'} → {p.nivel_alvo}</td><td>{p.gestor}</td><td>{p.ciclo}</td>
        <td>{dataBR(p.inicio)} a {dataBR(p.fim)}{p.atrasado && <span className="status CANCELADO"> atrasado</span>}</td>
        <td>{p.acoes_concluidas}/{p.acoes}</td><td><Status s={p.status} /></td></tr>)}
        {linhas.length === 0 && <tr><td colSpan={9} className="vazio">Nenhum PDI.</td></tr>}</tbody>
    </table>
  )
}

function Ciclos({ fechar }: { fechar: () => void }) {
  const lista = useCarga<any[]>(`${D}/ciclos`)
  const [f, setF] = useState({ codigo: '', nome: '', inicio: hoje(), fim: '' })
  const [erro, setErro] = useState('')
  const exec = async (fn: () => Promise<unknown>) => { try { setErro(''); await fn(); lista.recarregar() } catch (e: any) { setErro(e.message) } }
  return (
    <Modal titulo="Ciclos de desenvolvimento" onFechar={fechar} largo>
      <Avisos erro={erro} />
      <table><thead><tr><th>Ciclo</th><th>Período</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(c => <tr key={c.id}><td>{c.codigo} — {c.nome}</td><td>{dataBR(c.inicio)} a {dataBR(c.fim)}</td><td><Situacao s={c.status} /></td>
          <td>{c.status === 'ABERTO' && <button onClick={() => exec(() => api(`${D}/ciclos/${c.id}/encerrar`, { body: {} }))}>Encerrar</button>}</td></tr>)}</tbody></table>
      <h3>Novo ciclo</h3>
      <div className="form">
        <label className="span1">Código<input value={f.codigo} onChange={e => setF({ ...f, codigo: e.target.value })} /></label>
        <label className="span3">Nome<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} /></label>
        <label className="span1">Início<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
        <label className="span1">Fim<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => exec(async () => { await api(`${D}/ciclos`, { body: f }); setF({ codigo: '', nome: '', inicio: hoje(), fim: '' }) })}>Criar ciclo</button></div>
    </Modal>
  )
}

export function FormPDI({ pdi, fechar, salvo, requisito }: { pdi?: any; fechar: () => void; salvo: (p: any) => void; requisito?: any }) {
  const ref = useCarga<any>(`${D}/referencias`)
  const ciclos = useCarga<any[]>(`${D}/ciclos`)
  const comps = useCarga<any[]>(`${D}/competencias?status=ATIVA`)
  const [f, setF] = useState<any>(() => pdi ? {
    funcionario_id: pdi.funcionario_id, gestor_id: pdi.gestor_id, ciclo_id: pdi.ciclo_id, competencia_id: pdi.competencia_id,
    nivel_alvo: pdi.nivel_alvo, objetivo: pdi.objetivo, indicador: pdi.indicador, inicio: pdi.inicio, fim: pdi.fim,
    avaliacao_origem_id: pdi.avaliacao_origem_id, requisito_id: pdi.requisito_id,
    acoes: pdi.acoes_lista.map((a: any) => ({ id: a.id, tipo: a.tipo, descricao: a.descricao, responsavel_id: a.responsavel_id,
      prazo: a.prazo, treinamento_id: a.treinamento_id, obrigatoria: a.obrigatoria })), versao: pdi.versao,
  } : { funcionario_id: '', gestor_id: '', ciclo_id: '', competencia_id: requisito?.competencia_id ?? '', nivel_alvo: requisito?.nivel_minimo ?? 3,
    objetivo: '', indicador: '', inicio: hoje(), fim: '', avaliacao_origem_id: null, requisito_id: requisito?.id ?? null, acoes: [] })
  const [erro, setErro] = useState('')
  const campo = (k: string, num = false) => ({ value: f[k] ?? '', onChange: (e: any) => setF({ ...f, [k]: num ? Number(e.target.value) || '' : e.target.value }) })
  const acao = (i: number, k: string, v: any) => setF({ ...f, acoes: f.acoes.map((a: any, j: number) => j === i ? { ...a, [k]: v } : a) })
  const r = ref.dados
  const [sugerido, setSugerido] = useState<any | null>(null)
  useEffect(() => {
    if (pdi || !f.funcionario_id) return
    api<any>(`${D}/gestor-sugerido?funcionario_id=${f.funcionario_id}`).then(g => {
      setSugerido(g)
      if (g) setF((x: any) => ({ ...x, gestor_id: g.usuario_id }))
    }).catch(() => setSugerido(null))
  }, [f.funcionario_id, pdi])
  const salvar = async () => {
    try {
      setErro('')
      const corpo = { ...f, gestor_id: f.gestor_id || null, avaliacao_origem_id: f.avaliacao_origem_id || null, requisito_id: f.requisito_id || null,
        acoes: f.acoes.map((a: any) => ({ ...a, treinamento_id: a.treinamento_id || null })) }
      salvo(await api(pdi ? `${D}/pdis/${pdi.id}` : `${D}/pdis`, { method: pdi ? 'PUT' : 'POST', body: corpo }))
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <Modal titulo={pdi ? `Editar ${pdi.numero}` : 'Novo PDI'} onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      {!r ? <div className="carregando">Carregando…</div> : <>
        <div className="form">
          <label className="span2">Colaborador *<select disabled={!!pdi} {...campo('funcionario_id', true)}><option value="">—</option>
            {r.funcionarios.map((x: any) => <option key={x.id} value={x.id}>{x.nome} ({x.cargo})</option>)}</select></label>
          <label className="span2">Gestor<select {...campo('gestor_id', true)}><option value="">Chefe da área (organograma)</option>
            {r.usuarios.map((x: any) => <option key={x.id} value={x.id}>{x.nome}</option>)}</select>
            {!pdi && f.funcionario_id && <small className="muted">{sugerido ? `Organograma: ${sugerido.nome} (${sugerido.area}${sugerido.e_substituto ? ', substituto' : ''})`
              : 'Sem chefe no organograma para este funcionário: escolha o gestor.'}</small>}</label>
          <label className="span1">Ciclo *<select {...campo('ciclo_id', true)}><option value="">—</option>
            {(ciclos.dados ?? []).filter(c => c.status === 'ABERTO').map(c => <option key={c.id} value={c.id}>{c.codigo}</option>)}</select></label>
          <label className="span2">Competência-alvo *<select {...campo('competencia_id', true)}><option value="">—</option>
            {(comps.dados ?? []).map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
          <label className="span1">Nível-alvo *<input type="number" min={1} {...campo('nivel_alvo', true)} /></label>
          <label className="span4">Objetivo *<textarea rows={2} {...campo('objetivo')} /></label>
          <label className="span4">Indicador de sucesso *<input {...campo('indicador')} /></label>
          <label className="span1">Início *<input type="date" {...campo('inicio')} /></label>
          <label className="span1">Fim *<input type="date" {...campo('fim')} /></label>
          <label className="span2">Avaliação de desempenho de origem<select value={f.avaliacao_origem_id ?? ''} onChange={e => setF({ ...f, avaliacao_origem_id: Number(e.target.value) || null })}>
            <option value="">—</option>{r.avaliacoes_desempenho.filter((a: any) => a.funcionario_id === f.funcionario_id)
              .map((a: any) => <option key={a.id} value={a.id}>Ciclo {a.ciclo}</option>)}</select></label>
        </div>
        <h3>Ações de desenvolvimento</h3>
        <p className="muted">Curso ligado a um treinamento do RH só conclui quando o colaborador for aprovado nele, e mesmo assim não muda o nível: a competência é comprovada na avaliação.</p>
        <table>
          <thead><tr><th>Tipo</th><th>Descrição</th><th>Responsável</th><th>Prazo</th><th>Treinamento do RH</th><th>Obrigatória</th><th></th></tr></thead>
          <tbody>{f.acoes.map((a: any, i: number) => <tr key={i}>
            <td><select value={a.tipo} onChange={e => acao(i, 'tipo', e.target.value)}>{Object.entries(TIPO_ACAO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
            <td><input value={a.descricao} onChange={e => acao(i, 'descricao', e.target.value)} /></td>
            <td><select value={a.responsavel_id} onChange={e => acao(i, 'responsavel_id', Number(e.target.value))}><option value="">—</option>
              {r.usuarios.map((x: any) => <option key={x.id} value={x.id}>{x.nome}</option>)}</select></td>
            <td><input type="date" value={a.prazo} onChange={e => acao(i, 'prazo', e.target.value)} /></td>
            <td>{a.tipo === 'CURSO' ? <select value={a.treinamento_id ?? ''} onChange={e => acao(i, 'treinamento_id', Number(e.target.value) || null)}>
              <option value="">Externo (certificado)</option>{r.treinamentos.map((t: any) => <option key={t.id} value={t.id}>{t.curso} ({dataBR(t.data_inicio)})</option>)}</select> : '—'}</td>
            <td><input type="checkbox" checked={a.obrigatoria} onChange={e => acao(i, 'obrigatoria', e.target.checked)} /></td>
            <td><button className="perigo" onClick={() => setF({ ...f, acoes: f.acoes.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>)}</tbody>
        </table>
        <div className="botoes">
          <button onClick={() => setF({ ...f, acoes: [...f.acoes, { tipo: 'MENTORIA', descricao: '', responsavel_id: f.gestor_id || '', prazo: f.fim || '', treinamento_id: null, obrigatoria: true }] })}>+ Ação</button>
          <button className="primario" onClick={salvar}>{pdi ? 'Salvar' : 'Criar rascunho'}</button></div>
      </>}
    </Modal>
  )
}

// ---- PDI: ficha ------------------------------------------------------------------------------------------------

type Pedido = { titulo: string; rota: string; campos: ('motivo' | 'justificativa')[]; minimo?: number; perigo?: boolean }

export function FichaPDI() {
  const { id } = useParams()
  const navegar = useNavigate()
  const { pode } = useAuth()
  const { dados: p, erro, recarregar, setErro } = useCarga<any>(`${D}/pdis/${id}`)
  const [aba, setAba] = useState('Visão geral')
  const [ok, setOk] = useState('')
  const [editar, setEditar] = useState(false)
  const [editarMeu, setEditarMeu] = useState(false)
  const [pedido, setPedido] = useState<(Pedido & { valores: Record<string, string> }) | null>(null)
  const [concluir, setConcluir] = useState<any | null>(null)
  const [corrigir, setCorrigir] = useState<any | null>(null)
  const [checkin, setCheckin] = useState<any | null>(null)
  const [avaliacao, setAvaliacao] = useState<any | null>(null)
  const [replanejar, setReplanejar] = useState<any | null>(null)
  if (!p) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>

  const papeis: string[] = p.papeis
  const tem = (...x: string[]) => x.some(y => papeis.includes(y))
  const exec = async (rota: string, body: any, msg: string, opts: { form?: FormData } = {}) => {
    try {
      setErro(''); setOk('')
      const r = await api(`${D}/pdis/${p.id}${rota}`, opts.form ? { form: opts.form } : { body: { versao: p.versao, ...body } })
      setOk(msg); recarregar(); return r
    } catch (e: any) { setErro(e.message); return null }
  }
  const pedir = (x: Pedido) => setPedido({ ...x, valores: {} })
  const s = p.status
  const pactoMeu = (tem('GESTOR', 'RH') && !p.pacto_gestor) || (tem('COLABORADOR') && !tem('GESTOR', 'RH') && !p.pacto_colaborador_em)
    || (tem('RH') && !p.colaborador_tem_acesso && !p.pacto_colaborador_em)

  const ABAS = ['Visão geral', `Ações (${p.acoes_lista.length})`, `Check-ins (${p.checkins.length})`, 'Avaliações', `Documentos (${p.documentos.length})`, 'Histórico']
  return (
    <>
      <div className="topo">
        <h1>{p.numero}{p.revisao > 0 && <span className="muted"> · revisão {p.revisao}</span>} <Status s={s} /></h1>
        <div className="botoes">
          {tem('GESTOR', 'RH') && pode('RH_PDI') && ['RASCUNHO', 'PROPOSTO'].includes(s) && <button onClick={() => setEditar(true)}>Editar</button>}
          {tem('COLABORADOR') && !tem('GESTOR', 'RH') && p.origem === 'COLABORADOR' && s === 'RASCUNHO' && <button onClick={() => setEditarMeu(true)}>Editar minha proposta</button>}
          {s === 'PROPOSTO' && tem('GESTOR', 'RH') && <button onClick={() => pedir({ titulo: 'Devolver a proposta para ajuste', rota: '/devolver-proposta', campos: ['motivo'], minimo: 10 })}>Devolver proposta</button>}
          {s === 'RASCUNHO' && tem('RH', 'GESTOR', 'COLABORADOR') && <button className="primario" onClick={() => exec('/propor', {}, 'PDI proposto: aguardando o pacto.')}>Propor</button>}
          {s === 'PROPOSTO' && pactoMeu && (tem('RH') && !p.colaborador_tem_acesso && !p.pacto_colaborador_em
            ? <button className="primario" onClick={() => pedir({ titulo: 'Pactuar (ciência presencial do colaborador)', rota: '/pactuar', campos: ['justificativa'], minimo: 15 })}>Pactuar</button>
            : <button className="primario" onClick={() => exec('/pactuar', {}, 'Pacto registrado.')}>{tem('COLABORADOR') && !tem('GESTOR', 'RH') ? 'Dar ciência e pactuar' : 'Pactuar'}</button>)}
          {s === 'PACTUADO' && tem('GESTOR', 'RH') && <button className="primario" onClick={() => exec('/iniciar', {}, 'PDI iniciado.')}>Iniciar</button>}
          {s === 'EM_ANDAMENTO' && tem('RH', 'GESTOR', 'COLABORADOR') && <button className="primario" onClick={() => exec('/solicitar-avaliacao', {}, 'Avaliação solicitada.')}>Solicitar avaliação</button>}
          {p.pode_avaliar && <button className="primario" onClick={() => setAvaliacao({ metodo: 'OBSERVACAO_PRATICA', nivel_observado: p.nivel_alvo, evidencias: '', data: hoje() })}>Avaliar competência</button>}
          {s === 'EM_REVISAO' && tem('RH', 'GESTOR', 'AVALIADOR') && <button onClick={() => pedir({ titulo: 'Devolver para ações', rota: '/devolver', campos: ['motivo'], minimo: 15 })}>Devolver</button>}
          {['EM_REVISAO', 'EM_ANDAMENTO', 'SUSPENSO'].includes(s) && tem('RH', 'GESTOR') && <button onClick={() => setReplanejar({ motivo: '', novo_fim: '' })}>Replanejar</button>}
          {['PACTUADO', 'EM_ANDAMENTO'].includes(s) && tem('RH', 'GESTOR') && <button onClick={() => pedir({ titulo: 'Suspender PDI', rota: '/suspender', campos: ['motivo'], minimo: 15 })}>Suspender</button>}
          {s === 'SUSPENSO' && tem('RH', 'GESTOR') && <button onClick={() => exec('/retomar', {}, 'PDI retomado.')}>Retomar</button>}
          {['PACTUADO', 'EM_ANDAMENTO', 'SUSPENSO'].includes(s) && tem('RH', 'GESTOR') && <button onClick={() => pedir({ titulo: 'Reabrir o pacto (nova revisão)', rota: '/reabrir-pacto', campos: ['motivo'], minimo: 15 })}>Reabrir pacto</button>}
          {!['CONCLUIDO', 'REPLANEJADO', 'CANCELADO'].includes(s) && tem('RH', 'GESTOR') && <button className="perigo" onClick={() => pedir({ titulo: 'Cancelar PDI', rota: '/cancelar', campos: ['motivo'], minimo: 15, perigo: true })}>Cancelar</button>}
        </div>
      </div>
      <Avisos erro={erro} ok={ok} />
      <div className="abas">{ABAS.map(a => <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>{a}</button>)}</div>

      {aba === 'Visão geral' && <>
        <div className="cards">
          <Kpi rotulo="Colaborador" valor={p.funcionario} /><Kpi rotulo="Competência" valor={p.competencia} />
          <Kpi rotulo="Nível comprovado → alvo" valor={`${p.nivel_atual ?? '—'} → ${p.nivel_alvo}`} />
          <Kpi rotulo="Ações concluídas" valor={`${p.acoes_concluidas}/${p.acoes}`} />
        </div>
        <dl className="ficha">
          <dt>Gestor</dt><dd>{p.gestor}</dd><dt>Ciclo</dt><dd>{p.ciclo}</dd>
          {ORIGEM[p.origem] && <><dt>Origem</dt><dd>{ORIGEM[p.origem]}</dd></>}
          <dt>Período</dt><dd>{dataBR(p.inicio)} a {dataBR(p.fim)}{p.atrasado && <span className="status CANCELADO"> atrasado</span>}</dd>
          <dt>Objetivo</dt><dd>{p.objetivo}</dd><dt>Indicador de sucesso</dt><dd>{p.indicador}</dd>
          <dt>Pacto</dt><dd>gestor: {p.pacto_gestor ?? 'pendente'} · colaborador: {p.pacto_colaborador_em ? dataBR(p.pacto_colaborador_em) : 'pendente'}
            {!p.colaborador_tem_acesso && <span className="muted"> (sem acesso ao sistema: ciência presencial pelo RH)</span>}</dd>
          {p.motivo && <><dt>Último motivo</dt><dd>{p.motivo}</dd></>}
          {p.replanejado_de_id && <><dt>Replaneja</dt><dd><Link to={`/rh/pdi/${p.replanejado_de_id}`}>PDI anterior</Link></dd></>}
          {p.requisito_id && <><dt>Pedido de projeto</dt><dd>requisito nº {p.requisito_id}</dd></>}
        </dl>
      </>}

      {editarMeu && <EditarMinhaProposta pdi={p} fechar={() => setEditarMeu(false)} salvo={() => { setEditarMeu(false); recarregar() }} />}
      {aba.startsWith('Ações') && <table>
        <thead><tr><th>Tipo</th><th>Descrição</th><th>Responsável</th><th>Prazo</th><th>Situação</th><th>Evidência</th><th></th></tr></thead>
        <tbody>{p.acoes_lista.map((a: any) => <tr key={a.id}>
          <td>{TIPO_ACAO[a.tipo]}{a.treinamento_id && <div className="muted">treinamento do RH</div>}{!a.obrigatoria && <div className="muted">opcional</div>}</td>
          <td>{a.descricao}</td><td>{a.responsavel}</td><td>{dataBR(a.prazo)}</td><td><Situacao s={a.status} />{a.conclusao && <div className="muted">{dataBR(a.conclusao)}</div>}</td>
          <td>{a.evidencia ?? '—'}{a.historico.filter((h: any) => h.acao === 'CORRIGIR').length > 0 && <div className="muted">corrigida {a.historico.filter((h: any) => h.acao === 'CORRIGIR').length}×</div>}</td>
          <td className="acoes">
            {s === 'EM_ANDAMENTO' && a.status === 'PENDENTE' && <button className="primario" onClick={() => setConcluir({ acao: a, conclusao: hoje(), evidencia: '', arquivo: null })}>Concluir</button>}
            {['EM_ANDAMENTO', 'EM_REVISAO'].includes(s) && a.status === 'CONCLUIDA' && tem('RH', 'GESTOR', 'COLABORADOR') && <button onClick={() => setCorrigir({ acao: a, evidencia: a.evidencia ?? '', motivo: '' })}>Corrigir evidência</button>}
            {['PACTUADO', 'EM_ANDAMENTO'].includes(s) && a.status === 'PENDENTE' && tem('RH', 'GESTOR') && <button className="perigo" onClick={() => pedir({ titulo: `Cancelar ação: ${a.descricao}`, rota: `/acoes/${a.id}/cancelar`, campos: ['motivo'], minimo: 15, perigo: true })}>Cancelar</button>}
          </td></tr>)}</tbody>
      </table>}

      {aba.startsWith('Check-ins') && <>
        {['PACTUADO', 'EM_ANDAMENTO', 'EM_REVISAO'].includes(s) && tem('RH', 'GESTOR', 'COLABORADOR') &&
          <div className="botoes"><button className="primario" onClick={() => setCheckin({ data: hoje(), participantes: '', feedback: '', proximos_passos: '' })}>Registrar check-in</button></div>}
        <table><thead><tr><th>Data</th><th>Participantes</th><th>Feedback</th><th>Próximos passos</th><th>Registrado por</th></tr></thead>
          <tbody>{p.checkins.map((c: any) => <tr key={c.id}><td>{dataBR(c.data)}</td><td>{c.participantes}</td><td>{c.feedback}</td><td>{c.proximos_passos}</td><td>{c.autor}</td></tr>)}</tbody></table>
      </>}

      {aba === 'Avaliações' && <>
        <p className="muted">Só a avaliação (método, avaliador habilitado e evidência) muda a competência comprovada.</p>
        <table><thead><tr><th>Data</th><th>Método</th><th>Avaliador</th><th>Nível observado</th><th>Resultado</th><th>Evidências</th></tr></thead>
          <tbody>{p.avaliacoes.map((a: any) => <tr key={a.id}><td>{dataBR(a.data)}</td><td>{METODO[a.metodo]}</td><td>{a.avaliador}</td><td>{a.nivel_observado}</td>
            <td><Situacao s={a.resultado === 'ATINGIU' ? 'APROVADO' : 'REPROVADO'} /></td><td>{a.evidencias}</td></tr>)}
            {p.avaliacoes.length === 0 && <tr><td colSpan={6} className="vazio">Sem avaliação registrada{papeis.includes('RESPONSAVEL') && papeis.length === 1 ? ' (ou sem acesso)' : ''}.</td></tr>}</tbody></table>
      </>}

      {aba.startsWith('Documentos') && <>
        {!['CONCLUIDO', 'REPLANEJADO', 'CANCELADO'].includes(s) && <div className="filtros">
          <input type="file" onChange={async e => {
            const arq = e.target.files?.[0]; if (!arq) return
            const form = new FormData(); form.append('arquivo', arq)
            await exec('/documentos', null, 'Documento anexado.', { form }); e.target.value = ''
          }} /></div>}
        <table><thead><tr><th>Arquivo</th><th>Ação</th><th>Tamanho</th><th>SHA-256</th><th>Enviado por</th><th>Em</th></tr></thead>
          <tbody>{p.documentos.map((d: any) => <tr key={d.id}>
            <td><a href="#" onClick={e => { e.preventDefault(); baixar(`${D}/documentos/${d.id}/arquivo`, { nome: d.nome }) }}>{d.nome}</a></td>
            <td>{p.acoes_lista.find((a: any) => a.id === d.acao_id)?.descricao ?? '—'}</td><td>{Math.ceil(d.tamanho / 1024)} KB</td>
            <td><code title={d.sha256}>{d.sha256.slice(0, 16)}…</code></td><td>{d.enviado_por}</td><td>{dataBR(d.enviado_em)}</td></tr>)}</tbody></table>
      </>}

      {aba === 'Histórico' && <table><thead><tr><th>Quando</th><th>Quem</th><th>Ação</th><th>De → para</th><th>Detalhe</th></tr></thead>
        <tbody>{p.eventos.map((e: any, i: number) => <tr key={i}><td>{new Date(e.data).toLocaleString('pt-BR')}</td><td>{e.usuario ?? 'Sistema'}</td>
          <td>{rotuloCodigo(e.acao)}</td><td>{e.de ? `${ROTULO_STATUS[e.de] ?? e.de} → ` : ''}{ROTULO_STATUS[e.para] ?? e.para}</td><td>{e.detalhe ?? ''}</td></tr>)}</tbody></table>}

      {editar && <FormPDI pdi={p} fechar={() => setEditar(false)} salvo={() => { setEditar(false); setOk('PDI salvo.'); recarregar() }} />}

      {pedido && <Modal titulo={pedido.titulo} onFechar={() => setPedido(null)} estreito>
        {pedido.campos.map(c => <label key={c}>{c === 'motivo' ? 'Motivo' : 'Registro da ciência presencial'} (mínimo {pedido.minimo ?? 10} caracteres)
          <textarea rows={3} value={pedido.valores[c] ?? ''} onChange={e => setPedido({ ...pedido, valores: { ...pedido.valores, [c]: e.target.value } })} /></label>)}
        <div className="botoes"><button className={pedido.perigo ? 'perigo' : 'primario'} onClick={async () => {
          if (await exec(pedido.rota, pedido.valores, 'Registrado.')) setPedido(null)
        }}>Confirmar</button></div>
      </Modal>}

      {concluir && <Modal titulo={`Concluir: ${concluir.acao.descricao}`} onFechar={() => setConcluir(null)}>
        {concluir.acao.treinamento_id && <p className="muted">A evidência do treinamento (aprovação, frequência e nota) é preenchida pelo sistema. Isso não muda o nível.</p>}
        <label>Data de conclusão<input type="date" value={concluir.conclusao} onChange={e => setConcluir({ ...concluir, conclusao: e.target.value })} /></label>
        <label>Evidência (texto de 15+ caracteres ou arquivo)<textarea rows={3} value={concluir.evidencia} onChange={e => setConcluir({ ...concluir, evidencia: e.target.value })} /></label>
        <label>Arquivo de evidência<input type="file" onChange={e => setConcluir({ ...concluir, arquivo: e.target.files?.[0] ?? null })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          if (concluir.arquivo) {
            const form = new FormData(); form.append('arquivo', concluir.arquivo); form.append('acao_id', String(concluir.acao.id))
            if (!(await exec('/documentos', null, 'Arquivo anexado.', { form }))) return
          }
          const atual = await api(`${D}/pdis/${p.id}`)
          try {
            await api(`${D}/pdis/${p.id}/acoes/${concluir.acao.id}/concluir`, { body: { versao: atual.versao, conclusao: concluir.conclusao, evidencia: concluir.evidencia || null } })
            setConcluir(null); setOk('Ação concluída.'); recarregar()
          } catch (e: any) { setErro(e.message) }
        }}>Concluir ação</button></div>
      </Modal>}

      {corrigir && <Modal titulo="Corrigir evidência" onFechar={() => setCorrigir(null)}>
        <p className="muted">A evidência anterior fica no histórico da ação.</p>
        <label>Evidência<textarea rows={3} value={corrigir.evidencia} onChange={e => setCorrigir({ ...corrigir, evidencia: e.target.value })} /></label>
        <label>Motivo da correção<input value={corrigir.motivo} onChange={e => setCorrigir({ ...corrigir, motivo: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          if (await exec(`/acoes/${corrigir.acao.id}/corrigir`, { evidencia: corrigir.evidencia, motivo: corrigir.motivo }, 'Evidência corrigida.')) setCorrigir(null)
        }}>Salvar</button></div>
      </Modal>}

      {checkin && <Modal titulo="Check-in do PDI" onFechar={() => setCheckin(null)}>
        <label>Data<input type="date" value={checkin.data} onChange={e => setCheckin({ ...checkin, data: e.target.value })} /></label>
        <label>Participantes<input value={checkin.participantes} onChange={e => setCheckin({ ...checkin, participantes: e.target.value })} /></label>
        <label>Feedback<textarea rows={3} value={checkin.feedback} onChange={e => setCheckin({ ...checkin, feedback: e.target.value })} /></label>
        <label>Próximos passos<textarea rows={2} value={checkin.proximos_passos} onChange={e => setCheckin({ ...checkin, proximos_passos: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          try { await api(`${D}/pdis/${p.id}/checkins`, { body: checkin }); setCheckin(null); setOk('Check-in registrado.'); recarregar() }
          catch (e: any) { setErro(e.message) }
        }}>Registrar</button></div>
      </Modal>}

      {avaliacao && <Modal titulo={`Avaliar ${p.competencia} — ${p.funcionario}`} onFechar={() => setAvaliacao(null)}>
        <p className="muted">Alvo: nível {p.nivel_alvo}. Atingindo, o PDI conclui e o nível fica comprovado; abaixo do alvo, o gestor replaneja (o nível observado, se maior que o atual, já fica comprovado).</p>
        <label>Método<select value={avaliacao.metodo} onChange={e => setAvaliacao({ ...avaliacao, metodo: e.target.value })}>
          {Object.entries(METODO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Nível observado<input type="number" min={1} value={avaliacao.nivel_observado} onChange={e => setAvaliacao({ ...avaliacao, nivel_observado: Number(e.target.value) })} /></label>
        <label>Data<input type="date" value={avaliacao.data} onChange={e => setAvaliacao({ ...avaliacao, data: e.target.value })} /></label>
        <label>Evidências (mínimo 20 caracteres)<textarea rows={4} value={avaliacao.evidencias} onChange={e => setAvaliacao({ ...avaliacao, evidencias: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec('/avaliar', avaliacao, 'Avaliação registrada.')) setAvaliacao(null) }}>Registrar avaliação</button></div>
      </Modal>}

      {replanejar && <Modal titulo="Replanejar (lacuna remanescente)" onFechar={() => setReplanejar(null)}>
        <p className="muted">Este PDI fica como replanejado e nasce outro em rascunho, com as ações pendentes.</p>
        <label>Lacuna / motivo (mínimo 15 caracteres)<textarea rows={3} value={replanejar.motivo} onChange={e => setReplanejar({ ...replanejar, motivo: e.target.value })} /></label>
        <label>Novo prazo<input type="date" value={replanejar.novo_fim} onChange={e => setReplanejar({ ...replanejar, novo_fim: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          const novo = await exec('/replanejar', replanejar, 'Replanejado.'); if (novo) { setReplanejar(null); navegar(`/rh/pdi/${(novo as any).id}`) }
        }}>Replanejar</button></div>
      </Modal>}
    </>
  )
}

// ---- avaliador, colaborador e projetos --------------------------------------------------------------------

export function AvaliacoesCompetencia() {
  const lista = useCarga<any[]>(`${D}/aguardando-avaliacao`)
  return (
    <>
      <div className="topo"><h1>Avaliações de competência pendentes</h1></div>
      <p className="muted">PDIs com as ações encerradas aguardando avaliação independente. O colaborador não avalia o próprio PDI.</p>
      <Avisos erro={lista.erro} />
      <TabelaPDI linhas={lista.dados ?? []} />
    </>
  )
}

export function MeuDesenvolvimento() {
  const navegar = useNavigate()
  const meu = useCarga<any>(`${D}/minhas-competencias`)
  const meus = useCarga<any[]>(`${D}/pdis?escopo=meus`)
  const opcoes = useCarga<any>(`${D}/meu-pdi/opcoes`)
  const [propor, setPropor] = useState(false)
  const m = meu.dados
  const o = opcoes.dados
  return (
    <>
      <div className="topo"><h1>Meu desenvolvimento</h1>
        {o?.vinculado && <div className="botoes"><button className="primario" disabled={!o.gestor} onClick={() => setPropor(true)}>Propor meu PDI</button></div>}</div>
      <Avisos erro={meu.erro || meus.erro} />
      {o?.vinculado && <p className="muted">
        {o.gestor ? <>Seu gestor no organograma é <b>{o.gestor.nome}</b> ({o.gestor.area}{o.gestor.e_substituto ? ', substituto' : ''}). Você monta a proposta;
          ele revisa, pode ajustar ou devolver, e o plano vale depois do pacto de vocês dois. O RH acompanha e um avaliador confirma o resultado.</>
          : 'Sua área ainda não tem gestor no organograma: peça ao RH para cadastrar o chefe da área antes de propor um PDI.'}</p>}
      {m && !m.vinculado && <p className="muted">Seu usuário não está vinculado a um cadastro de funcionário. Os PDIs em que você é gestor ou responsável aparecem abaixo.</p>}
      {m?.vinculado && <>
        <h2>Minhas competências comprovadas</h2>
        <table><thead><tr><th>Competência</th><th>Nível</th><th>Escala</th><th>Como foi comprovada</th><th>Validade</th></tr></thead>
          <tbody>{m.proficiencias.map((p: any) => <tr key={p.id}><td>{p.competencia}</td><td>{p.nivel}</td><td>{p.escala}</td>
            <td>{METODO[p.metodo] ?? p.metodo} ({dataBR(p.validada_em)})</td><td>{p.validade ? dataBR(p.validade) : '—'}</td></tr>)}
            {m.proficiencias.length === 0 && <tr><td colSpan={5} className="vazio">Nenhuma competência comprovada ainda.</td></tr>}</tbody></table>
      </>}
      <h2>PDIs (meus, da minha equipe e com ações minhas)</h2>
      <TabelaPDI linhas={meus.dados ?? []} />
      {propor && o && <FormMeuPDI opcoes={o} fechar={() => setPropor(false)} salvo={p => navegar(`/rh/pdi/${p.id}`)} />}
    </>
  )
}

function EditarMinhaProposta({ pdi, fechar, salvo }: { pdi: any; fechar: () => void; salvo: () => void }) {
  const opcoes = useCarga<any>(`${D}/meu-pdi/opcoes`)
  if (!opcoes.dados) return null
  return <FormMeuPDI opcoes={opcoes.dados} pdi={pdi} fechar={fechar} salvo={salvo} />
}

/** Proposta do próprio colaborador: ciclo, competência, nível-alvo, objetivo e ações. O gestor vem do organograma. */
function FormMeuPDI({ opcoes, pdi, fechar, salvo }: { opcoes: any; pdi?: any; fechar: () => void; salvo: (p: any) => void }) {
  const { me } = useAuth()
  const [f, setF] = useState<any>(() => pdi ? {
    ciclo_id: pdi.ciclo_id, competencia_id: pdi.competencia_id, nivel_alvo: pdi.nivel_alvo, objetivo: pdi.objetivo, indicador: pdi.indicador,
    inicio: pdi.inicio, fim: pdi.fim, acoes: pdi.acoes_lista.map((a: any) => ({ id: a.id, tipo: a.tipo, descricao: a.descricao, responsavel_id: a.responsavel_id,
      prazo: a.prazo, treinamento_id: a.treinamento_id, obrigatoria: a.obrigatoria })), versao: pdi.versao,
  } : { ciclo_id: '', competencia_id: '', nivel_alvo: '', objetivo: '', indicador: '', inicio: hoje(), fim: '', acoes: [] })
  const [erro, setErro] = useState('')
  const campo = (k: string, num = false) => ({ value: f[k] ?? '', onChange: (e: any) => setF({ ...f, [k]: num ? Number(e.target.value) || '' : e.target.value }) })
  const acao = (i: number, k: string, v: any) => setF({ ...f, acoes: f.acoes.map((a: any, j: number) => j === i ? { ...a, [k]: v } : a) })
  const comp = opcoes.competencias.find((c: any) => c.id === f.competencia_id)
  const ciclo = opcoes.ciclos.find((c: any) => c.id === f.ciclo_id)
  const responsaveis = [{ id: me.usuario.id, nome: 'Eu' }, ...(opcoes.gestor ? [{ id: opcoes.gestor.usuario_id, nome: `${opcoes.gestor.nome} (gestor)` }] : [])]
  const salvar = async () => {
    try {
      setErro('')
      const acoes = f.acoes.map((a: any) => ({ ...a, treinamento_id: a.treinamento_id || null }))
      salvo(pdi ? await api(`${D}/pdis/${pdi.id}`, { method: 'PUT', body: { ...f, acoes, funcionario_id: pdi.funcionario_id, gestor_id: pdi.gestor_id } })
        : await api(`${D}/meu-pdi`, { body: { ...f, acoes } }))
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <Modal titulo={pdi ? `Editar minha proposta ${pdi.numero}` : 'Propor meu PDI'} onFechar={fechar} largo>
      <p className="muted">Gestor que vai revisar: <b>{opcoes.gestor?.nome ?? '—'}</b>. Depois de salvar, use "Propor" na ficha para enviar a ele.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label className="span1">Ciclo *<select {...campo('ciclo_id', true)}><option value="">—</option>
          {opcoes.ciclos.map((c: any) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>
          {ciclo && <small className="muted">{dataBR(ciclo.inicio)} a {dataBR(ciclo.fim)}</small>}</label>
        <label className="span2">Competência que quero desenvolver *<select {...campo('competencia_id', true)}><option value="">—</option>
          {opcoes.competencias.map((c: any) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>
          {comp && <small className="muted">Nível comprovado hoje: {comp.nivel_atual ?? 'nenhum'}</small>}</label>
        <label className="span1">Nível-alvo *<select {...campo('nivel_alvo', true)}><option value="">—</option>
          {(comp?.niveis ?? []).filter((n: number) => n > (comp?.nivel_atual ?? 0)).map((n: number) => <option key={n} value={n}>{n}</option>)}</select></label>
        <label className="span4">Objetivo *<textarea rows={2} placeholder="O que você quer conseguir fazer ao final" {...campo('objetivo')} /></label>
        <label className="span4">Como saber que deu certo *<input placeholder="Ex.: conduzir sozinho a medição de um ambiente completo" {...campo('indicador')} /></label>
        <label className="span1">Início *<input type="date" {...campo('inicio')} /></label>
        <label className="span1">Fim *<input type="date" {...campo('fim')} /></label>
      </div>
      <h3>Ações</h3>
      <table>
        <thead><tr><th>Tipo</th><th>Descrição</th><th>Responsável</th><th>Prazo</th><th></th></tr></thead>
        <tbody>{f.acoes.map((a: any, i: number) => <tr key={i}>
          <td><select value={a.tipo} onChange={e => acao(i, 'tipo', e.target.value)}>{Object.entries(TIPO_ACAO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
          <td><input value={a.descricao} onChange={e => acao(i, 'descricao', e.target.value)} /></td>
          <td><select value={a.responsavel_id} onChange={e => acao(i, 'responsavel_id', Number(e.target.value))}>
            {responsaveis.map(x => <option key={x.id} value={x.id}>{x.nome}</option>)}</select></td>
          <td><input type="date" value={a.prazo} onChange={e => acao(i, 'prazo', e.target.value)} /></td>
          <td><button className="perigo" onClick={() => setF({ ...f, acoes: f.acoes.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>)}
          {f.acoes.length === 0 && <tr><td colSpan={5} className="vazio">Inclua ao menos uma ação (curso, mentoria, projeto, leitura…).</td></tr>}</tbody>
      </table>
      <div className="botoes">
        <button onClick={() => setF({ ...f, acoes: [...f.acoes, { tipo: 'CURSO', descricao: '', responsavel_id: me.usuario.id, prazo: f.fim || '', treinamento_id: null, obrigatoria: true }] })}>+ Ação</button>
        <button className="primario" onClick={salvar}>{pdi ? 'Salvar' : 'Salvar proposta'}</button></div>
    </Modal>
  )
}

export function RequisitosProjetos() {
  const { pode } = useAuth()
  const navegar = useNavigate()
  const lista = useCarga<any[]>(`${D}/requisitos`)
  const comps = useCarga<any[]>(`${D}/competencias?status=ATIVA`)
  const [projetos, setProjetos] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [eleg, setEleg] = useState<any | null>(null)
  const [pdiPara, setPdiPara] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { if (pode('PRJ_PROJETOS')) api<any>('/projetos/projetos').then(r => setProjetos(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setProjetos([])) }, [pode])
  const exec = async (fn: () => Promise<unknown>) => { try { setErro(''); await fn(); lista.recarregar() } catch (e: any) { setErro(e.message) } }
  return (
    <>
      <div className="topo"><h1>Competências pedidas pelos projetos</h1>
        {pode('PRJ_REQUISITOS_COMPETENCIA', 'incluir') && <button className="primario" onClick={() => setNovo({ projeto_id: '', competencia_id: '', nivel_minimo: 3, quantidade: 1,
          periodo_inicio: hoje(), periodo_fim: '', justificativa: '' })}>Pedir competência</button>}</div>
      <p className="muted">O projeto recebe só quem está elegível (sim/não). Notas, avaliações e PDIs ficam no RH.</p>
      <Avisos erro={erro || lista.erro} />
      <table>
        <thead><tr><th>Projeto</th><th>Competência</th><th>Nível mínimo</th><th>Pessoas</th><th>Período</th><th>Pedido por</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(r => <tr key={r.id}>
          <td>{r.projeto}</td><td>{r.competencia}</td><td>{r.nivel_minimo}</td><td>{r.quantidade}</td><td>{dataBR(r.periodo_inicio)} a {dataBR(r.periodo_fim)}</td>
          <td>{r.solicitante}</td><td><Situacao s={r.status} /></td>
          <td className="acoes"><button onClick={() => exec(async () => setEleg({ r, ...(await api(`${D}/requisitos/${r.id}/elegibilidade`)) }))}>Elegibilidade</button>
            {r.status === 'ABERTO' && pode('RH_PDI', 'incluir') && <button onClick={() => setPdiPara(r)}>Abrir PDI</button>}
            {r.status === 'ABERTO' && pode('PRJ_REQUISITOS_COMPETENCIA', 'cancelar') && <button className="perigo" onClick={() => {
              const motivo = window.prompt('Motivo do cancelamento (10+ caracteres)'); if (motivo) exec(() => api(`${D}/requisitos/${r.id}/cancelar`, { body: { motivo } }))
            }}>Cancelar</button>}</td></tr>)}</tbody>
      </table>
      {eleg && <Modal titulo={`Elegíveis: ${eleg.r.competencia} (nível ${eleg.r.nivel_minimo}+)`} onFechar={() => setEleg(null)}>
        <div className="cards"><Kpi rotulo="Pedido" valor={eleg.quantidade} /><Kpi rotulo="Elegíveis" valor={eleg.elegiveis.length} />
          <Kpi rotulo="Lacuna" valor={eleg.lacuna} alerta={eleg.lacuna > 0} /><Kpi rotulo="Em desenvolvimento" valor={eleg.em_desenvolvimento} /></div>
        <table><thead><tr><th>Pessoa</th><th>Cargo</th><th>Elegível</th></tr></thead>
          <tbody>{eleg.elegiveis.map((e: any) => <tr key={e.funcionario_id}><td>{e.nome}</td><td>{e.cargo}</td><td>Sim</td></tr>)}
            {eleg.elegiveis.length === 0 && <tr><td colSpan={3} className="vazio">Ninguém com a competência comprovada no nível pedido.</td></tr>}</tbody></table>
      </Modal>}
      {novo && <Modal titulo="Pedir competência para o projeto" onFechar={() => setNovo(null)} largo>
        <div className="form">
          <label className="span2">Projeto<select value={novo.projeto_id} onChange={e => setNovo({ ...novo, projeto_id: Number(e.target.value) })}><option value="">—</option>
            {projetos.map(p => <option key={p.id} value={p.id}>{p.codigo} — {p.nome}</option>)}</select></label>
          <label className="span2">Competência<select value={novo.competencia_id} onChange={e => setNovo({ ...novo, competencia_id: Number(e.target.value) })}><option value="">—</option>
            {(comps.dados ?? []).filter(c => c.publicavel).map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
          <label className="span1">Nível mínimo<input type="number" min={1} value={novo.nivel_minimo} onChange={e => setNovo({ ...novo, nivel_minimo: Number(e.target.value) })} /></label>
          <label className="span1">Pessoas<input type="number" min={1} value={novo.quantidade} onChange={e => setNovo({ ...novo, quantidade: Number(e.target.value) })} /></label>
          <label className="span1">De<input type="date" value={novo.periodo_inicio} onChange={e => setNovo({ ...novo, periodo_inicio: e.target.value })} /></label>
          <label className="span1">Até<input type="date" value={novo.periodo_fim} onChange={e => setNovo({ ...novo, periodo_fim: e.target.value })} /></label>
          <label className="span4">Justificativa<textarea rows={2} value={novo.justificativa} onChange={e => setNovo({ ...novo, justificativa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => exec(async () => { await api(`${D}/requisitos`, { body: novo }); setNovo(null) })}>Enviar ao RH</button></div>
      </Modal>}
      {pdiPara && <FormPDI requisito={pdiPara} fechar={() => setPdiPara(null)} salvo={p => navegar(`/rh/pdi/${p.id}`)} />}
    </>
  )
}
