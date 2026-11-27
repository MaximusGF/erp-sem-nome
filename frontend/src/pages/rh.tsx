// lane B — RH: ciclo de pessoas, ponto, departamento pessoal, eSocial, SST, desenvolvimento e portal.
import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, MESES, num } from '../api'
import Modal from '../components/Modal'
import { useAuth } from '../auth'
import { Holerite } from './folha'
import { avisar, confirmar, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'
import { CadastroRostoModal } from './ponto_facial'  // claude-2 — rosto do ponto cadastrado na própria admissão

const anoAtual = Number(hoje().slice(0, 4))
const mesAtual = Number(hoje().slice(5, 7))
const DIAS_SEMANA = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']
const rotulo = (s?: string | null) => (s ?? '').replaceAll('_', ' ').toLowerCase().replace(/^./, c => c.toUpperCase())

// ---- utilitários -------------------------------------------------------------------------

function useLista(caminho: string | null) {
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(async () => {
    if (!caminho) return
    try { setLista(await api(caminho)); setErro('') } catch (e: any) { setErro(e.message) }
  }, [caminho])
  useEffect(() => { carregar() }, [carregar])
  return { lista, carregar, erro, setErro }
}

function useFuncionarios(situacao = 'ATIVO') {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api(`/folha/funcionarios?situacao=${situacao}`).then(setLista).catch(() => setLista([])) }, [situacao])
  return lista
}

function useCadastro(caminho: string) {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api(caminho).then(setLista).catch(() => setLista([])) }, [caminho])
  return lista
}

/** Executa uma ação de estado com confirmação e, se pedido, motivo; devolve o resultado ou null. */
async function acaoEstado(caminho: string, opcoes: { confirmar?: string; motivo?: string; body?: any } = {},
                          setErro?: (m: string) => void): Promise<any> {
  if (opcoes.confirmar && !(await confirmar(opcoes.confirmar))) return null
  let body = opcoes.body
  if (opcoes.motivo) {
    const m = await pedirTexto(opcoes.motivo)
    if (!m) return null
    body = { ...(body ?? {}), motivo: m }
  }
  try { return await api(caminho, { method: 'POST', body: body ?? {} }) } catch (e: any) { setErro?.(e.message); return null }
}

type Coluna = { campo: string; rotulo: string; tipo?: 'text' | 'number' | 'date' | 'time' | 'check' | 'select'; opcoes?: [string, string][]; largura?: number }

/** Grade editável (subformulário) para as abas "Grade" do contrato do Atlas. */
function Grade({ titulo, linhas, colunas, onChange, nova, somenteLeitura }: {
  titulo: string; linhas: any[]; colunas: Coluna[]; onChange: (l: any[]) => void; nova: () => any; somenteLeitura?: boolean
}) {
  const alterar = (i: number, campo: string, valor: any) => onChange(linhas.map((l, n) => n === i ? { ...l, [campo]: valor } : l))
  return (
    <div className="span4">
      <h3>{titulo}</h3>
      <div className="tabela"><table>
        <thead><tr>{colunas.map(c => <th key={c.campo}>{c.rotulo}</th>)}{!somenteLeitura && <th />}</tr></thead>
        <tbody>{linhas.map((l, i) => (
          <tr key={i}>{colunas.map(c => (
            <td key={c.campo}>{somenteLeitura ? String(l[c.campo] ?? '') : c.tipo === 'check'
              ? <input type="checkbox" checked={!!l[c.campo]} onChange={e => alterar(i, c.campo, e.target.checked)} />
              : c.tipo === 'select'
                ? <select value={l[c.campo] ?? ''} onChange={e => alterar(i, c.campo, e.target.value)}>
                  <option value="" />{c.opcoes!.map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select>
                : <input type={c.tipo ?? 'text'} step={c.tipo === 'number' ? '0.01' : undefined} style={{ width: c.largura }}
                  value={l[c.campo] ?? ''} onChange={e => alterar(i, c.campo, e.target.value)} />}</td>))}
            {!somenteLeitura && <td><button type="button" className="pequeno perigo" onClick={() => onChange(linhas.filter((_, n) => n !== i))}>Remover</button></td>}
          </tr>))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Nenhuma linha.</div>}</div>
      {!somenteLeitura && <button type="button" className="pequeno" onClick={() => onChange([...linhas, nova()])}>Adicionar linha</button>}
    </div>
  )
}

function Status({ s }: { s: string }) {
  const cor = ['APROVADA', 'CONCLUIDA', 'CONCLUIDO', 'PROCESSADO', 'INTEGRADA', 'ATIVO', 'VALIDO', 'CONTRATADO', 'ATENDIDA', 'CIENTE', 'PREENCHIDA', 'ENCERRADO'].includes(s) ? 'FATURADO'
    : ['CANCELADA', 'CANCELADO', 'REPROVADA', 'REJEITADO', 'REPROVADO', 'RECUSADA', 'EXCLUIDO'].includes(s) ? 'CANCELADO' : 'ABERTO'
  return <span className={`status ${cor}`}>{rotulo(s)}</span>
}

const opcoesFunc = (fs: any[]) => fs.map(f => <option key={f.id} value={f.id}>{f.matricula} — {f.nome}</option>)
const nomeFunc = (fs: any[], id: any) => fs.find(f => String(f.id) === String(id))?.nome ?? `#${id}`

// ---- painel de RH (ERP-0197) e auditoria trabalhista ---------------------------------------

export function PainelRH() {
  const [comp, setComp] = useState({ ano: anoAtual, mes: mesAtual })
  const [p, setP] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/folha/painel?ano=${comp.ano}&mes=${comp.mes}`).then(setP).catch(e => setErro(e.message)) }, [comp])
  const kpis: [string, any, boolean][] = p ? [['Headcount', p.headcount, false], ['Admissões no mês', p.admissoes_mes, false],
    ['Desligamentos', p.desligamentos, false], ['Férias previstas (60 dias)', p.ferias_previstas, false], ['Afastamentos', p.afastamentos, false],
    ['Horas extras lançadas', num(p.horas_extras, 2), false], ['Vagas em aberto', p.vagas_abertas, false],
    ['Folha prevista (salários + encargos + provisões)', p.folha_prevista, true], ['Folha calculada', p.folha_calculada, true]] : []
  return <>
    <div className="topo"><h1>Painel de RH</h1></div>
    <div className="filtros">
      <label>Mês<select value={comp.mes} onChange={e => setComp({ ...comp, mes: Number(e.target.value) })}>{MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
      <label>Ano<input type="number" style={{ width: 90 }} value={comp.ano} onChange={e => setComp({ ...comp, ano: Number(e.target.value) })} /></label>
    </div>
    {erro && <div className="erro">{erro}</div>}
    {p && <>
      <div className="cards">{kpis.map(([r, v, m]) => <div key={r} className="card kpi"><div className="rotulo">{r}</div><div className="valor">{m ? brl(v) : v}</div></div>)}</div>
      <p className="muted">Encargos estimados {brl(p.encargos_estimados)} (INSS patronal, RAT, terceiros e FGTS) · Provisões de 13º e férias {brl(p.provisoes_estimadas)}</p>
      <div className="tabela"><table><thead><tr><th>Métrica</th><th>Período</th><th className="num">Quantidade</th></tr></thead>
        <tbody>{p.indicadores.map((i: any, n: number) => <tr key={n}><td>{i.metrica}</td><td>{i.periodo}</td><td className="num">{num(i.quantidade, i.metrica.includes('%') ? 2 : 0)}</td></tr>)}</tbody></table></div>
    </>}
  </>
}

export function AuditoriaTrabalhista() {
  const { lista, erro } = useLista('/folha/auditoria-trabalhista')
  const [gravidade, setGravidade] = useState('')
  const filtrada = lista.filter(p => !gravidade || p.gravidade === gravidade)
  return <>
    <div className="topo"><h1>Auditoria trabalhista</h1></div>
    <p className="muted">Pendências calculadas dos dados do RH: férias vencidas, ASO, experiência, banco de horas, interjornada, horas extras acima do limite, eSocial e rescisões.</p>
    <div className="filtros"><label>Gravidade<select value={gravidade} onChange={e => setGravidade(e.target.value)}><option value="">Todas</option><option>ALTA</option><option>MEDIA</option></select></label></div>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Gravidade</th><th>Tipo</th><th>Funcionário</th><th>Descrição</th><th>Data</th></tr></thead>
      <tbody>{filtrada.map((p, i) => <tr key={i}><td><span className={`status ${p.gravidade === 'ALTA' ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(p.gravidade)}</span></td>
        <td>{rotulo(p.tipo)}</td><td>{p.funcionario}</td><td>{p.descricao}</td><td>{dataBR(p.data)}</td></tr>)}</tbody></table>
      {filtrada.length === 0 && <div className="vazio">Nenhuma pendência.</div>}</div>
  </>
}

// ---- requisição de vaga (ERP-0198) e quadro de lotação ---------------------------------------

export function Vagas() {
  const { pode, me } = useAuth()
  const [aba, setAba] = useState<'vagas' | 'quadro'>('vagas')
  const [status, setStatus] = useState('')
  const vagas = useLista(`/folha/vagas${status ? `?status=${status}` : ''}`)
  const quadro = useLista('/folha/quadro')
  const cargos = useCadastro('/folha/cargos')
  const deps = useCadastro('/folha/departamentos')
  const [form, setForm] = useState<any | null>(null)
  const [q, setQ] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ...form, departamento_id: Number(form.departamento_id), cargo_id: Number(form.cargo_id), quantidade_vagas: Number(form.quantidade_vagas),
        salario_minimo: Number(form.salario_minimo), salario_maximo: Number(form.salario_maximo), centro_custo_id: form.centro_custo_id ? Number(form.centro_custo_id) : null }
      await api(`/folha/vagas${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); vagas.carregar(); quadro.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const salvarQuadro = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      await api('/folha/quadro', { body: { departamento_id: Number(q.departamento_id), cargo_id: Number(q.cargo_id), quantidade_prevista: Number(q.quantidade_prevista), observacao: q.observacao || null } })
      setQ(null); quadro.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const acao = async (v: any, nome: string, opcoes: any) => {
    setErro('')
    const r = await acaoEstado(`/folha/vagas/${v.id}/${nome}`, opcoes, setErro)
    if (r) { setDet(r); vagas.carregar() }
  }
  const decidir = async (v: any, aprovar: boolean) => {
    const parecer = await pedirTexto(aprovar ? 'Parecer (opcional)' : 'Motivo da reprovação')
    if (parecer === null) return
    await acao(v, 'decidir', { body: { aprovar, parecer } })
  }
  return <>
    <div className="topo"><h1>Requisição de vaga e quadro de lotação</h1>
      {aba === 'vagas' && pode('RH_VAGAS', 'incluir') && <button className="primario" onClick={() => { setErro(''); setForm({ departamento_id: '', cargo_id: '', gestor_solicitante: '', motivo: 'SUBSTITUICAO', justificativa: '', quantidade_vagas: 1, salario_minimo: '', salario_maximo: '', tipo_contratacao: 'EXPERIENCIA', aprovacao_orcamento: '' }) }}>Nova requisição</button>}
      {aba === 'quadro' && pode('RH_VAGAS', 'incluir') && <button className="primario" onClick={() => { setErro(''); setQ({ departamento_id: '', cargo_id: '', quantidade_prevista: 1, observacao: '' }) }}>Posição no quadro</button>}
    </div>
    <div className="abas"><button className={aba === 'vagas' ? 'ativa' : ''} onClick={() => setAba('vagas')}>Requisições</button>
      <button className={aba === 'quadro' ? 'ativa' : ''} onClick={() => setAba('quadro')}>Quadro de lotação</button></div>
    {(erro || vagas.erro) && !form && !q && !det && <div className="erro">{erro || vagas.erro}</div>}
    {aba === 'vagas' && <>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>
        {['RASCUNHO', 'EM_APROVACAO', 'APROVADA', 'REPROVADA', 'PREENCHIDA', 'CANCELADA'].map(s => <option key={s} value={s}>{rotulo(s)}</option>)}</select></label></div>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Cargo</th><th>Departamento</th><th>Motivo</th><th className="num">Vagas</th><th className="num">Preenchidas</th><th>Faixa</th><th>Situação</th><th /></tr></thead>
        <tbody>{vagas.lista.map(v => <tr key={v.id}><td>{v.numero}</td><td>{v.cargo}</td><td>{v.departamento}</td><td>{rotulo(v.motivo)}</td>
          <td className="num">{v.quantidade_vagas}</td><td className="num">{v.preenchidas}</td><td>{brl(v.salario_minimo)} a {brl(v.salario_maximo)}</td><td><Status s={v.status} /></td>
          <td><button className="pequeno" onClick={() => { setErro(''); setDet(v) }}>Abrir</button></td></tr>)}</tbody></table>
        {vagas.lista.length === 0 && <div className="vazio">Nenhuma requisição.</div>}</div>
    </>}
    {aba === 'quadro' && <div className="tabela"><table><thead><tr><th>Departamento</th><th>Cargo</th><th className="num">Previsto</th><th className="num">Ocupados</th><th className="num">Vagas em aberto</th><th className="num">Disponível</th><th className="num">Custo previsto</th></tr></thead>
      <tbody>{quadro.lista.map(x => <tr key={x.id}><td>{x.departamento}</td><td>{x.cargo}</td><td className="num">{x.quantidade_prevista}</td><td className="num">{x.ocupados}</td>
        <td className="num">{x.vagas_abertas}</td><td className="num">{x.disponivel}</td><td className="num">{brl(x.custo_previsto)}</td></tr>)}</tbody></table>
      {quadro.lista.length === 0 && <div className="vazio">Nenhuma posição planejada.</div>}</div>}
    {form && <Modal largo titulo={form.id ? `Requisição ${form.numero}` : 'Nova requisição de vaga'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Contexto corporativo</h3><div className="form">
        <label className="span2">Empresa / filial<input disabled value={me.filiais.find(f => f.id === me.filial_id)?.nome ?? ''} /></label>
        <label className="span2">Departamento<select required value={form.departamento_id} onChange={e => setForm({ ...form, departamento_id: e.target.value })}><option value="" />{deps.map(d => <option key={d.id} value={d.id}>{d.descricao}</option>)}</select></label>
        <label className="span2">Centro de custo (id)<input type="number" value={form.centro_custo_id ?? ''} onChange={e => setForm({ ...form, centro_custo_id: e.target.value })} /></label>
        <label className="span2">Tipo de contratação<select value={form.tipo_contratacao} onChange={e => setForm({ ...form, tipo_contratacao: e.target.value })}>
          <option value="INDETERMINADO">Prazo indeterminado</option><option value="EXPERIENCIA">Experiência</option><option value="APRENDIZ">Aprendiz</option></select></label>
      </div><h3>Identificação e operação</h3><div className="form">
        <label className="span2">Cargo<select required value={form.cargo_id} onChange={e => setForm({ ...form, cargo_id: e.target.value })}><option value="" />{cargos.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label className="span2">Gestor solicitante<input required value={form.gestor_solicitante} onChange={e => setForm({ ...form, gestor_solicitante: e.target.value })} /></label>
        <label className="span1">Motivo<select value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })}><option value="SUBSTITUICAO">Substituição</option><option value="AUMENTO_QUADRO">Aumento de quadro</option><option value="NOVA_POSICAO">Nova posição</option></select></label>
        <label className="span1">Quantidade de vagas<input type="number" min={1} required value={form.quantidade_vagas} onChange={e => setForm({ ...form, quantidade_vagas: e.target.value })} /></label>
        <label className="span1">Salário mínimo da faixa<input type="number" step="0.01" required value={form.salario_minimo} onChange={e => setForm({ ...form, salario_minimo: e.target.value })} /></label>
        <label className="span1">Salário máximo da faixa<input type="number" step="0.01" required value={form.salario_maximo} onChange={e => setForm({ ...form, salario_maximo: e.target.value })} /></label>
        <label className="span2">Aprovação de orçamento<input required value={form.aprovacao_orcamento} onChange={e => setForm({ ...form, aprovacao_orcamento: e.target.value })} placeholder="Ex.: orçado 2026, linha 12" /></label>
        <label className="span4">Justificativa<textarea required minLength={10} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
      </div><div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar rascunho</button></div></form>
    </Modal>}
    {q && <Modal estreito titulo="Posição no quadro de lotação" onFechar={() => setQ(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={salvarQuadro}>
        <label className="span4">Departamento<select required value={q.departamento_id} onChange={e => setQ({ ...q, departamento_id: e.target.value })}><option value="" />{deps.map(d => <option key={d.id} value={d.id}>{d.descricao}</option>)}</select></label>
        <label className="span4">Cargo<select required value={q.cargo_id} onChange={e => setQ({ ...q, cargo_id: e.target.value })}><option value="" />{cargos.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label className="span2">Quantidade prevista<input type="number" min={0} required value={q.quantidade_prevista} onChange={e => setQ({ ...q, quantidade_prevista: e.target.value })} /></label>
        <label className="span4">Observação<input value={q.observacao} onChange={e => setQ({ ...q, observacao: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setQ(null)}>Cancelar</button><button className="primario">Salvar</button></div>
      </form></Modal>}
    {det && !form && <Modal largo titulo={`Requisição ${det.numero} — ${rotulo(det.status)}`} onFechar={() => setDet(null)}>
      {erro && <div className="erro">{erro}</div>}
      <p>{det.cargo} · {det.departamento} · {det.quantidade_vagas} vaga(s) · {brl(det.salario_minimo)} a {brl(det.salario_maximo)} · {rotulo(det.motivo)}</p>
      <p className="muted">{det.justificativa}</p>
      <Grade titulo="Etapas de aprovação" somenteLeitura linhas={det.etapas.map((e: any) => ({ ...e, status: rotulo(e.status), responsavel_id: e.responsavel_id ? `#${e.responsavel_id}` : '' }))}
        colunas={[{ campo: 'nivel', rotulo: 'Nível' }, { campo: 'descricao', rotulo: 'Etapa' }, { campo: 'responsavel_id', rotulo: 'Responsável' }, { campo: 'status', rotulo: 'Status' }, { campo: 'parecer', rotulo: 'Parecer' }]}
        onChange={() => undefined} nova={() => ({})} />
      <div className="botoes">
        {det.status === 'RASCUNHO' && pode('RH_VAGAS', 'alterar') && <button onClick={() => { setForm({ ...det }); setDet(null) }}>Editar</button>}
        {det.status === 'RASCUNHO' && pode('RH_VAGAS', 'enviar') && <button className="primario" onClick={() => acao(det, 'enviar', { confirmar: 'Enviar a requisição para aprovação?' })}>Enviar para aprovação</button>}
        {det.status === 'EM_APROVACAO' && pode('RH_VAGAS', 'aprovar') && <><button className="primario" onClick={() => decidir(det, true)}>Aprovar etapa</button><button className="perigo" onClick={() => decidir(det, false)}>Reprovar</button></>}
        {!['PREENCHIDA', 'CANCELADA'].includes(det.status) && pode('RH_VAGAS', 'cancelar') && <button className="perigo" onClick={() => acao(det, 'cancelar', { motivo: 'Motivo do cancelamento' })}>Cancelar requisição</button>}
      </div>
    </Modal>}
  </>
}

// ---- recrutamento e seleção (ERP-0199) -------------------------------------------------------

const ETAPAS = ['TRIAGEM', 'ENTREVISTA_RH', 'ENTREVISTA_GESTOR', 'TESTE_TECNICO', 'PROPOSTA']

export function Recrutamento() {
  const { pode } = useAuth()
  const [vagaFiltro, setVagaFiltro] = useState('')
  const vagas = useLista('/folha/vagas?status=APROVADA')
  const cands = useLista(`/folha/candidaturas${vagaFiltro ? `?requisicao_id=${vagaFiltro}` : ''}`)
  const [form, setForm] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [sub, setSub] = useState<{ tipo: string; dados: any } | null>(null)
  const [erro, setErro] = useState('')
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ...form, requisicao_id: Number(form.requisicao_id), pretensao_salarial: form.pretensao_salarial ? Number(form.pretensao_salarial) : null }
      await api(`/folha/candidaturas${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); cands.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const enviarSub = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const d = { ...sub!.dados }
      for (const k of ['nota', 'salario_proposto']) if (d[k] !== undefined) d[k] = d[k] === '' ? null : Number(d[k])
      const r = await api(`/folha/candidaturas/${det.id}/${sub!.tipo}`, { body: d })
      setSub(null); cands.carregar()
      if (sub!.tipo === 'contratar') { setDet(null); await avisar(`Admissão ${r.numero} aberta. Conclua a documentação em Admissões.`) } else setDet(r)
    } catch (e: any) { setErro(e.message) }
  }
  const vaga = (id: any) => vagas.lista.find(v => v.id === id)
  return <>
    <div className="topo"><h1>Recrutamento e seleção</h1>
      {pode('RH_RECRUTAMENTO', 'incluir') && <button className="primario" onClick={() => { setErro(''); setForm({ requisicao_id: vagaFiltro, nome: '', cpf: '', email: '', telefone: '', fonte: 'SITE', curriculo: '', pretensao_salarial: '' }) }}>Novo candidato</button>}</div>
    <div className="filtros"><label>Vaga<select value={vagaFiltro} onChange={e => setVagaFiltro(e.target.value)}><option value="">Todas</option>
      {vagas.lista.map(v => <option key={v.id} value={v.id}>{v.numero} — {v.cargo}</option>)}</select></label></div>
    {(erro || cands.erro) && !form && !det && <div className="erro">{erro || cands.erro}</div>}
    <div className="tabela"><table><thead><tr><th>Candidato</th><th>Vaga</th><th>Fonte</th><th>Etapa</th><th>Data</th><th className="num">Pretensão</th><th>Resultado</th><th /></tr></thead>
      <tbody>{cands.lista.map(c => <tr key={c.id}><td>{c.nome}</td><td>{vaga(c.requisicao_id)?.cargo ?? `#${c.requisicao_id}`}</td><td>{rotulo(c.fonte)}</td><td>{rotulo(c.etapa)}</td>
        <td>{dataBR(c.data_etapa)}</td><td className="num">{c.pretensao_salarial ? brl(c.pretensao_salarial) : ''}</td><td><Status s={c.resultado} /></td>
        <td><button className="pequeno" onClick={() => { setErro(''); setDet(c) }}>Abrir</button></td></tr>)}</tbody></table>
      {cands.lista.length === 0 && <div className="vazio">Nenhum candidato.</div>}</div>
    {form && <Modal largo titulo={form.id ? 'Editar candidato' : 'Novo candidato'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Identificação e operação</h3><div className="form">
        <label className="span2">Vaga<select required value={form.requisicao_id} onChange={e => setForm({ ...form, requisicao_id: e.target.value })}><option value="" />{vagas.lista.map(v => <option key={v.id} value={v.id}>{v.numero} — {v.cargo}</option>)}</select></label>
        <label className="span2">Candidato<input required value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
        <label className="span1">CPF<input required value={form.cpf} onChange={e => setForm({ ...form, cpf: e.target.value })} /></label>
        <label className="span1">Fonte<select value={form.fonte} onChange={e => setForm({ ...form, fonte: e.target.value })}>{['INDICACAO', 'SITE', 'LINKEDIN', 'AGENCIA', 'INTERNO', 'OUTROS'].map(f => <option key={f} value={f}>{rotulo(f)}</option>)}</select></label>
        <label className="span1">E-mail<input value={form.email ?? ''} onChange={e => setForm({ ...form, email: e.target.value })} /></label>
        <label className="span1">Telefone<input value={form.telefone ?? ''} onChange={e => setForm({ ...form, telefone: e.target.value })} /></label>
        <label className="span1">Pretensão salarial<input type="number" step="0.01" value={form.pretensao_salarial ?? ''} onChange={e => setForm({ ...form, pretensao_salarial: e.target.value })} /></label>
        <label className="span4">Currículo (obrigatório para candidato externo)<textarea value={form.curriculo ?? ''} onChange={e => setForm({ ...form, curriculo: e.target.value })} /></label>
      </div><div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
    {det && !form && !sub && <Modal largo titulo={`${det.nome} — ${rotulo(det.etapa)}`} onFechar={() => setDet(null)}>
      {erro && <div className="erro">{erro}</div>}
      <p>Resultado: <Status s={det.resultado} /> {det.motivo_resultado} · Entrevistador: {det.entrevistador ?? '—'} · Salário proposto: {det.salario_proposto ? brl(det.salario_proposto) : '—'}</p>
      {det.avaliacao_tecnica && <p className="muted">Avaliação técnica: {det.avaliacao_tecnica}</p>}
      <Grade titulo="Entrevistas" somenteLeitura linhas={det.entrevistas.map((x: any) => ({ ...x, data: dataBR(x.data) }))}
        colunas={[{ campo: 'data', rotulo: 'Data' }, { campo: 'entrevistador', rotulo: 'Entrevistador' }, { campo: 'nota', rotulo: 'Nota' }, { campo: 'parecer', rotulo: 'Parecer' }]} onChange={() => undefined} nova={() => ({})} />
      {det.resultado === 'EM_ANDAMENTO' && <div className="botoes">
        {pode('RH_RECRUTAMENTO', 'alterar') && <button onClick={() => { setForm({ ...det }); setDet(null) }}>Editar</button>}
        {pode('RH_RECRUTAMENTO', 'alterar') && <button onClick={() => setSub({ tipo: 'entrevistas', dados: { data: hoje(), entrevistador: '', nota: '', parecer: '' } })}>Registrar entrevista</button>}
        {pode('RH_RECRUTAMENTO', 'avancar') && det.etapa !== 'PROPOSTA' && <button className="primario" onClick={() => setSub({ tipo: 'avancar', dados: { etapa: ETAPAS[ETAPAS.indexOf(det.etapa) + 1], data: hoje(), entrevistador: det.entrevistador ?? '', avaliacao_tecnica: '', salario_proposto: '' } })}>Avançar etapa</button>}
        {pode('RH_RECRUTAMENTO', 'contratar') && det.etapa === 'PROPOSTA' && <button className="primario" onClick={() => setSub({ tipo: 'contratar', dados: { matricula: '', data_nascimento: '', sexo: 'F', pis: '', data_admissao: hoje(7), data_fim_experiencia: '' } })}>Contratar</button>}
        {pode('RH_RECRUTAMENTO', 'reprovar') && <button className="perigo" onClick={() => setSub({ tipo: 'encerrar', dados: { resultado: 'REPROVADO', motivo: '' } })}>Encerrar candidatura</button>}
      </div>}
    </Modal>}
    {sub && <Modal titulo={{ entrevistas: 'Registrar entrevista', avancar: 'Avançar etapa', contratar: 'Contratar candidato', encerrar: 'Encerrar candidatura' }[sub.tipo] ?? ''} onFechar={() => setSub(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={enviarSub}>
        {Object.keys(sub.dados).map(k => (
          <label key={k} className={['parecer', 'motivo', 'avaliacao_tecnica'].includes(k) ? 'span4' : 'span2'}>{rotulo(k)}
            {k === 'etapa' ? <select value={sub.dados.etapa} onChange={e => setSub({ ...sub, dados: { ...sub.dados, etapa: e.target.value } })}>{ETAPAS.slice(1).map(x => <option key={x} value={x}>{rotulo(x)}</option>)}</select>
              : k === 'sexo' ? <select value={sub.dados.sexo} onChange={e => setSub({ ...sub, dados: { ...sub.dados, sexo: e.target.value } })}><option value="F">Feminino</option><option value="M">Masculino</option></select>
                : k === 'resultado' ? <select value={sub.dados.resultado} onChange={e => setSub({ ...sub, dados: { ...sub.dados, resultado: e.target.value } })}><option value="REPROVADO">Reprovado</option><option value="DESISTENTE">Desistente</option></select>
                  : ['parecer', 'motivo', 'avaliacao_tecnica'].includes(k) ? <textarea value={sub.dados[k]} onChange={e => setSub({ ...sub, dados: { ...sub.dados, [k]: e.target.value } })} />
                    : <input type={k.startsWith('data') ? 'date' : ['nota', 'salario_proposto'].includes(k) ? 'number' : 'text'} step="0.01" value={sub.dados[k]}
                      onChange={e => setSub({ ...sub, dados: { ...sub.dados, [k]: e.target.value } })} />}</label>))}
        <div className="span4 botoes"><button type="button" onClick={() => setSub(null)}>Cancelar</button><button className="primario">Confirmar</button></div>
      </form></Modal>}
  </>
}

// ---- admissão (ERP-0200) --------------------------------------------------------------------

const TIPOS_DOC: [string, string][] = ['DOCUMENTO_IDENTIDADE', 'CTPS', 'ASO', 'COMPROVANTE_RESIDENCIA', 'RESERVISTA', 'TITULO_ELEITOR', 'CERTIDAO', 'FOTO', 'CONTA_BANCARIA', 'DEPENDENTES', 'OUTROS'].map(t => [t, rotulo(t)])

export function Admissoes() {
  const { pode } = useAuth()
  const [status, setStatus] = useState('RASCUNHO')
  const adm = useLista(`/folha/admissoes${status ? `?status=${status}` : ''}`)
  const cargos = useCadastro('/folha/cargos')
  const deps = useCadastro('/folha/departamentos')
  const escalas = useCadastro('/folha/escalas')
  const sindicatos = useCadastro('/folha/sindicatos')
  const [perfis, setPerfis] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [aba, setAba] = useState('contexto')
  const [erro, setErro] = useState('')
  const [resultado, setResultado] = useState<any | null>(null)
  useEffect(() => { if (pode('SEG_PERFIS')) api('/perfis').then(setPerfis).catch(() => setPerfis([])) }, [pode])
  const novo = () => ({ cpf: '', nome: '', data_nascimento: '', sexo: 'F', pis: '', matricula: '', cargo_id: '', departamento_id: '', nivel_salarial: '', sindicato_id: '',
    escala_id: '', tipo_salario: 'MENSALISTA', salario: '', horas_mensais: 220, regime_contrato: 'EXPERIENCIA', data_admissao: hoje(7), data_fim_experiencia: '',
    dependentes_irrf: 0, email_acesso: '', perfil_acesso_id: '', documentos: [] })
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    const n = (v: any) => (v === '' || v === null || v === undefined ? null : Number(v))
    try {
      const body = { ...form, cargo_id: Number(form.cargo_id), departamento_id: Number(form.departamento_id), sindicato_id: n(form.sindicato_id), escala_id: n(form.escala_id),
        salario: Number(form.salario), horas_mensais: Number(form.horas_mensais), dependentes_irrf: Number(form.dependentes_irrf), perfil_acesso_id: n(form.perfil_acesso_id),
        nivel_salarial: form.nivel_salarial || null, data_fim_experiencia: form.data_fim_experiencia || null, email_acesso: form.email_acesso || null,
        documentos: form.documentos.map((d: any) => ({ ...d, validade: d.validade || null, validado: !!d.validado })) }
      await api(`/folha/admissoes${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); adm.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const acao = async (a: any, nome: string, opcoes: any) => {
    setErro('')
    const r = await acaoEstado(`/folha/admissoes/${a.id}/${nome}`, opcoes, setErro)
    if (r) { adm.carregar(); if (nome === 'efetivar') setResultado({ ...r, adm: a }) }
  }
  // claude-2 — o rosto do ponto faz parte da admissão: cadastrado logo depois de efetivar (com o colaborador presente)
  const [rosto, setRosto] = useState<any>(null)
  const pessoaDoRosto = (a: any, funcionarioId: number, temUsuario: boolean) =>
    ({ id: funcionarioId, nome: a.nome, matricula: a.matricula, cargo: a.cargo, departamento: deps.find(d => d.id === a.departamento_id)?.descricao, tem_usuario: temUsuario })
  const campo = (k: string, r: string, props: any = {}) => <label className={props.className ?? 'span1'}>{r}<input value={form[k] ?? ''} onChange={e => setForm({ ...form, [k]: e.target.value })} {...props} /></label>
  return <>
    <div className="topo"><h1>Admissão</h1>{pode('RH_ADMISSOES', 'incluir') && <button className="primario" onClick={() => { setErro(''); setAba('contexto'); setForm(novo()) }}>Nova admissão</button>}</div>
    <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option><option value="RASCUNHO">Em andamento</option><option value="CONCLUIDA">Concluídas</option><option value="CANCELADA">Canceladas</option></select></label></div>
    {(erro || adm.erro) && !form && <div className="erro">{erro || adm.erro}</div>}
    <div className="tabela"><table><thead><tr><th>Nº</th><th>Nome</th><th>Matrícula</th><th>Cargo</th><th>Admissão</th><th className="num">Salário</th><th>Pendências</th><th>Situação</th><th /></tr></thead>
      <tbody>{adm.lista.map(a => <tr key={a.id}><td>{a.numero}</td><td>{a.nome}</td><td>{a.matricula}</td><td>{a.cargo}</td><td>{dataBR(a.data_admissao)}</td><td className="num">{brl(a.salario)}</td>
        <td>{a.pendencias.length ? <span className="aviso">{a.pendencias.length} pendência(s)</span> : ''}</td><td><Status s={a.status} /></td>
        <td className="acoes">{a.status === 'RASCUNHO' && <>
          {pode('RH_ADMISSOES', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setAba('contexto'); setForm({ ...a, documentos: a.documentos.map((d: any) => ({ ...d })) }) }}>Editar</button>}
          {pode('RH_ADMISSOES', 'efetivar') && <button className="pequeno primario" onClick={() => acao(a, 'efetivar', { confirmar: 'Efetivar a admissão? O funcionário será cadastrado e o S-2200 gerado.' })}>Efetivar</button>}
          {pode('RH_ADMISSOES', 'cancelar') && <button className="pequeno perigo" onClick={() => acao(a, 'cancelar', { motivo: 'Motivo do cancelamento' })}>Cancelar</button>}</>}
          {a.status === 'CONCLUIDA' && a.funcionario_id && (a.tem_rosto ? <span className="status APROVADO">Rosto do ponto cadastrado</span>
            : pode('RH_PONTO', 'incluir') && <button className="pequeno" onClick={() => setRosto(pessoaDoRosto(a, a.funcionario_id, !!a.usuario_id))}>Cadastrar rosto do ponto</button>)}{/* claude-2 */}</td></tr>)}</tbody></table>
      {adm.lista.length === 0 && <div className="vazio">Nenhuma admissão.</div>}</div>
    {form && <Modal largo titulo={form.id ? `Admissão ${form.numero}` : 'Nova admissão'} onFechar={() => setForm(null)}>
      {erro && <div className="erro" style={{ whiteSpace: 'pre-wrap' }}>{erro}</div>}
      {form.pendencias?.length > 0 && <div className="aviso">{form.pendencias.join(' · ')}</div>}
      <div className="abas">{[['contexto', 'Contexto corporativo'], ['identificacao', 'Identificação e operação'], ['fiscal', 'Admissão e documentos'], ['acesso', 'Acesso ao sistema']].map(([k, r]) =>
        <button key={k} type="button" className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}</div>
      <form onSubmit={salvar}>
        {aba === 'contexto' && <div className="form">
          <label className="span2">Departamento<select required value={form.departamento_id} onChange={e => setForm({ ...form, departamento_id: e.target.value })}><option value="" />{deps.map(d => <option key={d.id} value={d.id}>{d.descricao}</option>)}</select></label>
          <label className="span2">Regime do contrato<select value={form.regime_contrato} onChange={e => setForm({ ...form, regime_contrato: e.target.value })}><option value="INDETERMINADO">Prazo indeterminado</option><option value="EXPERIENCIA">Experiência</option><option value="APRENDIZ">Aprendiz</option></select></label>
          <label className="span2">Sindicato<select value={form.sindicato_id ?? ''} onChange={e => setForm({ ...form, sindicato_id: e.target.value })}><option value="" />{sindicatos.map(s => <option key={s.id} value={s.id}>{s.nome}</option>)}</select></label>
          <label className="span2">Jornada (escala)<select value={form.escala_id ?? ''} onChange={e => setForm({ ...form, escala_id: e.target.value })}><option value="" />{escalas.map(s => <option key={s.id} value={s.id}>{s.codigo} — {s.descricao}</option>)}</select></label>
        </div>}
        {aba === 'identificacao' && <div className="form">
          {campo('nome', 'Nome completo', { className: 'span2', required: true })}
          {campo('cpf', 'CPF', { required: true })}{campo('pis', 'PIS/PASEP', { required: true })}
          {campo('data_nascimento', 'Data de nascimento', { type: 'date', required: true })}
          <label className="span1">Sexo<select value={form.sexo} onChange={e => setForm({ ...form, sexo: e.target.value })}><option value="F">Feminino</option><option value="M">Masculino</option></select></label>
          {campo('matricula', 'Matrícula', { required: true })}
          {campo('dependentes_irrf', 'Dependentes IRRF', { type: 'number', min: 0 })}
          <label className="span2">Cargo<select required value={form.cargo_id} onChange={e => setForm({ ...form, cargo_id: e.target.value })}><option value="" />{cargos.map(c => <option key={c.id} value={c.id}>{c.descricao} (CBO {c.cbo})</option>)}</select></label>
          {campo('nivel_salarial', 'Nível salarial')}
          <label className="span1">Tipo de salário<select value={form.tipo_salario} onChange={e => setForm({ ...form, tipo_salario: e.target.value })}><option value="MENSALISTA">Mensalista</option><option value="HORISTA">Horista</option></select></label>
          {campo('salario', 'Salário contratual', { type: 'number', step: '0.01', required: true })}
          {campo('horas_mensais', 'Horas mensais', { type: 'number', min: 1, max: 220 })}
        </div>}
        {aba === 'fiscal' && <div className="form">
          {campo('data_admissao', 'Data de admissão', { type: 'date', required: true })}
          {form.regime_contrato === 'EXPERIENCIA' && campo('data_fim_experiencia', 'Fim da experiência', { type: 'date' })}
          <Grade titulo="Documentos admissionais (identidade, CTPS, ASO e comprovante de residência são obrigatórios)" linhas={form.documentos}
            colunas={[{ campo: 'tipo', rotulo: 'Tipo', tipo: 'select', opcoes: TIPOS_DOC }, { campo: 'arquivo', rotulo: 'Arquivo / referência' }, { campo: 'validade', rotulo: 'Validade', tipo: 'date' }, { campo: 'validado', rotulo: 'Validado', tipo: 'check' }]}
            onChange={l => setForm({ ...form, documentos: l })} nova={() => ({ tipo: '', arquivo: '', validade: '', validado: false })} />
        </div>}
        {aba === 'acesso' && <div className="form">
          <p className="span4 muted">Ao efetivar, cria a conta do colaborador com o perfil escolhido, restrita à filial, com senha provisória e troca obrigatória.</p>
          {campo('email_acesso', 'E-mail de acesso', { className: 'span2', type: 'email' })}
          <label className="span2">Perfil<select value={form.perfil_acesso_id ?? ''} onChange={e => setForm({ ...form, perfil_acesso_id: e.target.value })}><option value="" />{perfis.map(p => <option key={p.id} value={p.id}>{p.sistema} — {p.nome}</option>)}</select></label>
        </div>}
        <div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div>
      </form></Modal>}
    {resultado && <Modal estreito titulo="Admissão efetivada" onFechar={() => setResultado(null)}>
      <p>Funcionário cadastrado (#{resultado.funcionario_id}). Evento S-2200 gerado para o eSocial.</p>
      {resultado.senha_provisoria && <p>Conta criada. Senha provisória (exibida uma única vez): <strong>{resultado.senha_provisoria}</strong></p>}
      {pode('RH_PONTO', 'incluir') && <p className="muted">Último passo: com o colaborador presente, cadastre o rosto dele para o ponto. Se ele não estiver aqui agora, faça depois pela lista de admissões concluídas.</p>}{/* claude-2 */}
      <div className="botoes"><button onClick={() => setResultado(null)}>Fechar</button>
        {pode('RH_PONTO', 'incluir') && resultado.adm && <button className="primario" onClick={() => { setRosto(pessoaDoRosto(resultado.adm, resultado.funcionario_id, !!resultado.usuario_id)); setResultado(null) }}>Cadastrar o rosto agora</button>}</div></Modal>}
    {rosto && <CadastroRostoModal quem={rosto} onFechar={() => setRosto(null)} onCadastrado={() => adm.carregar()} />}{/* claude-2 */}
  </>
}

// ---- cargos e remuneração (ERP-0203), sindicatos e organograma --------------------------------

function NoOrganograma({ n, nivel, editar }: { n: any; nivel: number; editar?: (n: any) => void }): React.ReactElement {
  return <>
    <tr><td style={{ paddingLeft: 8 + nivel * 24 }}>{n.codigo} — {n.descricao}</td><td>{n.responsavel ?? ''}</td><td className="num">{n.headcount}</td><td className="num">{n.quadro_previsto}</td>
      <td>{editar && <button className="pequeno" onClick={() => editar(n)}>Posicionar</button>}</td></tr>
    {n.filhos.map((f: any) => <NoOrganograma key={f.id} n={f} nivel={nivel + 1} editar={editar} />)}
  </>
}

export function CargosRemuneracao() {
  const { pode } = useAuth()
  const [aba, setAba] = useState<'cargos' | 'sindicatos' | 'organograma'>('cargos')
  const cargos = useLista('/folha/remuneracao/cargos')
  const sind = useLista('/folha/sindicatos')
  const org = useLista('/folha/organograma')
  const deps = useCadastro('/folha/departamentos')
  const funcs = useFuncionarios()
  const [form, setForm] = useState<any | null>(null)
  const [fs, setFs] = useState<any | null>(null)
  const [pos, setPos] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const salvarCargo = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ...form, piso_salarial: Number(form.piso_salarial || 0), salario_referencia: form.salario_referencia ? Number(form.salario_referencia) : null,
        nivel_hierarquico: form.nivel_hierarquico || null, faixas: form.faixas.map((x: any) => ({ ...x, salario_minimo: Number(x.salario_minimo), salario_maximo: Number(x.salario_maximo) })) }
      await api(`/folha/remuneracao/cargos${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); cargos.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const salvarSind = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      await api(`/folha/sindicatos${fs.id ? `/${fs.id}` : ''}`, { method: fs.id ? 'PUT' : 'POST', body: { ...fs, data_base_mes: Number(fs.data_base_mes), piso_salarial: Number(fs.piso_salarial || 0) } })
      setFs(null); sind.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const salvarPos = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      await api(`/folha/organograma/${pos.id}`, { method: 'PUT', body: { pai_id: pos.pai_id ? Number(pos.pai_id) : null, responsavel_id: pos.responsavel_id ? Number(pos.responsavel_id) : null } })
      setPos(null); org.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Cargos e remuneração</h1>
      {aba === 'cargos' && pode('RH_REMUNERACAO', 'incluir') && <button className="primario" onClick={() => { setErro(''); setForm({ codigo: '', descricao: '', cbo: '', piso_salarial: 0, nivel_hierarquico: '', salario_referencia: '', unidade_negocio: '', competencias_exigidas: '', faixas: [] }) }}>Novo cargo</button>}
      {aba === 'sindicatos' && pode('RH_REMUNERACAO', 'incluir') && <button className="primario" onClick={() => { setErro(''); setFs({ codigo: '', nome: '', cnpj: '', data_base_mes: 1, piso_salarial: 0, ativo: true }) }}>Novo sindicato</button>}</div>
    <div className="abas">{([['cargos', 'Cargos e faixas'], ['sindicatos', 'Sindicatos'], ['organograma', 'Organograma']] as const).map(([k, r]) =>
      <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{r}</button>)}</div>
    {erro && !form && !fs && !pos && <div className="erro">{erro}</div>}
    {aba === 'cargos' && <div className="tabela"><table><thead><tr><th>Código</th><th>Cargo</th><th>CBO</th><th>Nível</th><th className="num">Piso</th><th>Faixas</th><th className="num">Ocupantes</th><th /></tr></thead>
      <tbody>{cargos.lista.map(c => <tr key={c.id}><td>{c.codigo}</td><td>{c.descricao}</td><td>{c.cbo}</td><td>{rotulo(c.nivel_hierarquico)}</td><td className="num">{brl(c.piso_salarial)}</td>
        <td>{c.faixas.map((x: any) => `${x.nivel}: ${brl(x.salario_minimo)}–${brl(x.salario_maximo)}`).join(' · ')}</td><td className="num">{c.ocupantes}</td>
        <td>{pode('RH_REMUNERACAO', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setForm({ ...c, faixas: c.faixas.map((x: any) => ({ ...x })) }) }}>Editar</button>}</td></tr>)}</tbody></table>
      {cargos.lista.length === 0 && <div className="vazio">Nenhum cargo.</div>}</div>}
    {aba === 'sindicatos' && <div className="tabela"><table><thead><tr><th>Código</th><th>Sindicato</th><th>CNPJ</th><th>Data-base</th><th className="num">Piso</th><th>Ativo</th><th /></tr></thead>
      <tbody>{sind.lista.map(s => <tr key={s.id}><td>{s.codigo}</td><td>{s.nome}</td><td>{s.cnpj}</td><td>{MESES[s.data_base_mes - 1]}</td><td className="num">{brl(s.piso_salarial)}</td><td>{s.ativo ? 'Sim' : 'Não'}</td>
        <td>{pode('RH_REMUNERACAO', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setFs({ ...s }) }}>Editar</button>}</td></tr>)}</tbody></table>
      {sind.lista.length === 0 && <div className="vazio">Nenhum sindicato.</div>}</div>}
    {aba === 'organograma' && <div className="tabela"><table><thead><tr><th>Departamento</th><th>Responsável</th><th className="num">Headcount</th><th className="num">Quadro previsto</th><th /></tr></thead>
      <tbody>{org.lista.map(n => <NoOrganograma key={n.id} n={n} nivel={0} editar={pode('RH_REMUNERACAO', 'alterar') ? (x: any) => { setErro(''); setPos({ id: x.id, descricao: x.descricao, pai_id: x.pai_id ?? '', responsavel_id: '' }) } : undefined} />)}</tbody></table></div>}
    {form && <Modal largo titulo={form.id ? `Cargo ${form.codigo}` : 'Novo cargo'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvarCargo}><h3>Identificação e operação</h3><div className="form">
        <label className="span1">Código<input required value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
        <label className="span2">Cargo<input required value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
        <label className="span1">Código CBO<input required pattern="\d{6}" value={form.cbo} onChange={e => setForm({ ...form, cbo: e.target.value })} /></label>
        <label className="span1">Nível hierárquico<select value={form.nivel_hierarquico ?? ''} onChange={e => setForm({ ...form, nivel_hierarquico: e.target.value })}><option value="" />{['OPERACIONAL', 'TECNICO', 'ADMINISTRATIVO', 'SUPERVISAO', 'GERENCIAL', 'DIRETORIA'].map(n => <option key={n} value={n}>{rotulo(n)}</option>)}</select></label>
        <label className="span1">Piso salarial<input type="number" step="0.01" value={form.piso_salarial} onChange={e => setForm({ ...form, piso_salarial: e.target.value })} /></label>
        <label className="span1">Salário de referência<input type="number" step="0.01" value={form.salario_referencia ?? ''} onChange={e => setForm({ ...form, salario_referencia: e.target.value })} /></label>
        <label className="span1">Unidade de negócio<input value={form.unidade_negocio ?? ''} onChange={e => setForm({ ...form, unidade_negocio: e.target.value })} /></label>
      </div><h3>Contábil e rateios</h3><div className="form">
        <label className="span4">Competências exigidas<textarea value={form.competencias_exigidas ?? ''} onChange={e => setForm({ ...form, competencias_exigidas: e.target.value })} /></label>
        <Grade titulo="Faixas salariais" linhas={form.faixas} onChange={l => setForm({ ...form, faixas: l })} nova={() => ({ nivel: '', salario_minimo: '', salario_maximo: '', vigencia: `${anoAtual}-01-01` })}
          colunas={[{ campo: 'nivel', rotulo: 'Nível', largura: 70 }, { campo: 'salario_minimo', rotulo: 'Salário mínimo', tipo: 'number' }, { campo: 'salario_maximo', rotulo: 'Salário máximo', tipo: 'number' }, { campo: 'vigencia', rotulo: 'Vigência', tipo: 'date' }]} />
      </div><div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
    {fs && <Modal estreito titulo={fs.id ? 'Editar sindicato' : 'Novo sindicato'} onFechar={() => setFs(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={salvarSind}>
        <label className="span1">Código<input required value={fs.codigo} onChange={e => setFs({ ...fs, codigo: e.target.value })} /></label>
        <label className="span3">Nome<input required value={fs.nome} onChange={e => setFs({ ...fs, nome: e.target.value })} /></label>
        <label className="span2">CNPJ<input required value={fs.cnpj} onChange={e => setFs({ ...fs, cnpj: e.target.value })} /></label>
        <label className="span1">Data-base<select value={fs.data_base_mes} onChange={e => setFs({ ...fs, data_base_mes: e.target.value })}>{MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
        <label className="span1">Piso<input type="number" step="0.01" value={fs.piso_salarial} onChange={e => setFs({ ...fs, piso_salarial: e.target.value })} /></label>
        <label className="check span4"><input type="checkbox" checked={fs.ativo} onChange={e => setFs({ ...fs, ativo: e.target.checked })} /> Ativo</label>
        <div className="span4 botoes"><button type="button" onClick={() => setFs(null)}>Cancelar</button><button className="primario">Salvar</button></div>
      </form></Modal>}
    {pos && <Modal estreito titulo={`Posicionar ${pos.descricao}`} onFechar={() => setPos(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={salvarPos}>
        <label className="span4">Departamento superior<select value={pos.pai_id} onChange={e => setPos({ ...pos, pai_id: e.target.value })}><option value="">(raiz)</option>{deps.filter(d => d.id !== pos.id).map(d => <option key={d.id} value={d.id}>{d.descricao}</option>)}</select></label>
        <label className="span4">Responsável<select value={pos.responsavel_id} onChange={e => setPos({ ...pos, responsavel_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
        <div className="span4 botoes"><button type="button" onClick={() => setPos(null)}>Cancelar</button><button className="primario">Salvar</button></div>
      </form></Modal>}
  </>
}

// ---- escalas e jornadas (ERP-0204) ------------------------------------------------------------

export function Escalas() {
  const { pode } = useAuth()
  const esc = useLista('/folha/escalas')
  const funcs = useFuncionarios()
  const [form, setForm] = useState<any | null>(null)
  const [atr, setAtr] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const hm = (t: string) => (t ?? '').slice(0, 5)
  const carga = (dias: any[]) => dias.reduce((s, d) => {
    if (!d.entrada || !d.saida) return s
    const [h1, m1] = d.entrada.split(':').map(Number), [h2, m2] = d.saida.split(':').map(Number)
    let t = h2 * 60 + m2 - (h1 * 60 + m1); if (t <= 0) t += 1440
    return s + t - Number(d.intervalo_minutos || 0)
  }, 0) / 60
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ...form, carga_semanal: Number(form.carga_semanal), intervalo_minutos: Number(form.intervalo_minutos), tolerancia_minutos: Number(form.tolerancia_minutos),
        tolerancia_diaria: Number(form.tolerancia_diaria), banco_validade_meses: Number(form.banco_validade_meses), data_base_ciclo: form.data_base_ciclo || null,
        dias: form.tipo_jornada === '12X36' ? [] : form.dias.map((d: any) => ({ dia_semana: Number(d.dia_semana), entrada: hm(d.entrada), saida: hm(d.saida), intervalo_minutos: Number(d.intervalo_minutos || 0) })) }
      await api(`/folha/escalas${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); esc.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const atribuir = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try { await api(`/folha/escalas/${atr.id}/atribuir`, { body: { funcionario_id: Number(atr.funcionario_id), inicio: atr.inicio } }); setAtr(null); esc.carregar() } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Escalas e jornadas</h1>{pode('RH_ESCALAS', 'incluir') && <button className="primario" onClick={() => {
      setErro(''); setForm({ codigo: '', descricao: '', tipo_jornada: 'SEMANAL', carga_semanal: 44, turno_inicio: '08:00', turno_fim: '17:48', intervalo_minutos: 60, trabalha_feriados: false,
        tolerancia_minutos: 5, tolerancia_diaria: 10, banco_horas: false, banco_validade_meses: 6, data_base_ciclo: '', ativa: true,
        dias: [0, 1, 2, 3, 4].map(d => ({ dia_semana: d, entrada: '08:00', saida: '17:48', intervalo_minutos: 60 })) })
    }}>Nova escala</button>}</div>
    {erro && !form && !atr && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th>Tipo</th><th className="num">Carga semanal</th><th>Turno</th><th>Banco de horas</th><th className="num">Funcionários</th><th /></tr></thead>
      <tbody>{esc.lista.map(e => <tr key={e.id}><td>{e.codigo}</td><td>{e.descricao}</td><td>{e.tipo_jornada}</td><td className="num">{num(e.carga_semanal, 2)}h</td><td>{hm(e.turno_inicio)}–{hm(e.turno_fim)}</td>
        <td>{e.banco_horas ? `Sim (${e.banco_validade_meses} meses)` : 'Não'}</td><td className="num">{e.funcionarios.filter((f: any) => !f.fim).length}</td>
        <td className="acoes">{pode('RH_ESCALAS', 'alterar') && <><button className="pequeno" onClick={() => { setErro(''); setForm({ ...e, turno_inicio: hm(e.turno_inicio), turno_fim: hm(e.turno_fim), data_base_ciclo: e.data_base_ciclo ?? '', dias: e.dias.map((d: any) => ({ ...d, entrada: hm(d.entrada), saida: hm(d.saida) })) }) }}>Editar</button>
          <button className="pequeno" onClick={() => { setErro(''); setAtr({ id: e.id, descricao: e.descricao, funcionario_id: '', inicio: hoje() }) }}>Atribuir</button></>}</td></tr>)}</tbody></table>
      {esc.lista.length === 0 && <div className="vazio">Nenhuma escala.</div>}</div>
    {form && <Modal largo titulo={form.id ? `Escala ${form.codigo}` : 'Nova escala'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Identificação e operação</h3><div className="form">
        <label className="span1">Código<input required value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
        <label className="span2">Descrição<input required value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
        <label className="span1">Tipo de jornada<select value={form.tipo_jornada} onChange={e => setForm({ ...form, tipo_jornada: e.target.value })}><option value="SEMANAL">Semanal</option><option value="12X36">12x36</option><option value="PARCIAL">Tempo parcial</option></select></label>
        <label className="span1">Carga semanal (h)<input type="number" step="0.01" value={form.carga_semanal} onChange={e => setForm({ ...form, carga_semanal: e.target.value })} /></label>
        <label className="span1">Turno início<input type="time" value={form.turno_inicio} onChange={e => setForm({ ...form, turno_inicio: e.target.value })} /></label>
        <label className="span1">Turno fim<input type="time" value={form.turno_fim} onChange={e => setForm({ ...form, turno_fim: e.target.value })} /></label>
        <label className="span1">Intervalo (min)<input type="number" value={form.intervalo_minutos} onChange={e => setForm({ ...form, intervalo_minutos: e.target.value })} /></label>
        <label className="span1">Tolerância por marcação (min)<input type="number" max={5} value={form.tolerancia_minutos} onChange={e => setForm({ ...form, tolerancia_minutos: e.target.value })} /></label>
        <label className="span1">Tolerância diária (min)<input type="number" max={10} value={form.tolerancia_diaria} onChange={e => setForm({ ...form, tolerancia_diaria: e.target.value })} /></label>
        {form.tipo_jornada === '12X36' && <label className="span1">Data-base do ciclo<input type="date" value={form.data_base_ciclo} onChange={e => setForm({ ...form, data_base_ciclo: e.target.value })} /></label>}
        <label className="check span2"><input type="checkbox" checked={form.trabalha_feriados} onChange={e => setForm({ ...form, trabalha_feriados: e.target.checked })} /> Trabalha em feriados</label>
      </div><h3>Banco de horas</h3><div className="form">
        <label className="check span2"><input type="checkbox" checked={form.banco_horas} onChange={e => setForm({ ...form, banco_horas: e.target.checked })} /> Usa banco de horas</label>
        {form.banco_horas && <label className="span1">Validade dos créditos (meses)<input type="number" min={1} max={12} value={form.banco_validade_meses} onChange={e => setForm({ ...form, banco_validade_meses: e.target.value })} /></label>}
      </div>
      {form.tipo_jornada !== '12X36' && <div className="form"><Grade titulo={`Jornadas (soma ${num(carga(form.dias), 2)}h)`} linhas={form.dias} onChange={l => setForm({ ...form, dias: l })}
        nova={() => ({ dia_semana: '5', entrada: '08:00', saida: '12:00', intervalo_minutos: 0 })}
        colunas={[{ campo: 'dia_semana', rotulo: 'Dia da semana', tipo: 'select', opcoes: DIAS_SEMANA.map((d, i) => [String(i), d]) }, { campo: 'entrada', rotulo: 'Entrada', tipo: 'time' }, { campo: 'saida', rotulo: 'Saída', tipo: 'time' }, { campo: 'intervalo_minutos', rotulo: 'Intervalo (min)', tipo: 'number' }]} /></div>}
      <div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
    {atr && <Modal estreito titulo={`Atribuir ${atr.descricao}`} onFechar={() => setAtr(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={atribuir}>
        <label className="span4">Funcionário<select required value={atr.funcionario_id} onChange={e => setAtr({ ...atr, funcionario_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
        <label className="span2">Início<input type="date" required value={atr.inicio} onChange={e => setAtr({ ...atr, inicio: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setAtr(null)}>Cancelar</button><button className="primario">Atribuir</button></div>
      </form></Modal>}
  </>
}

// ---- ponto eletrônico (ERP-0205) ---------------------------------------------------------------

export function PontoEletronico() {
  const { pode } = useAuth()
  const funcs = useFuncionarios()
  const [filtro, setFiltro] = useState({ funcionario_id: '', inicio: `${hoje().slice(0, 8)}01`, fim: hoje() })
  const [espelho, setEspelho] = useState<any[]>([])
  const ajustes = useLista(`/folha/ponto/ajustes${filtro.funcionario_id ? `?funcionario_id=${filtro.funcionario_id}` : ''}`)
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const consultar = useCallback(async () => {
    if (!filtro.funcionario_id) { setEspelho([]); return }
    try { setEspelho(await api(`/folha/ponto/espelho?funcionario_id=${filtro.funcionario_id}&inicio=${filtro.inicio}&fim=${filtro.fim}`)); setErro('') } catch (e: any) { setErro(e.message) }
  }, [filtro])
  useEffect(() => { consultar() }, [consultar])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ...form, funcionario_id: Number(form.funcionario_id), data_hora: form.operacao === 'INCLUSAO' ? form.data_hora : null,
        marcacao_importada_id: form.marcacao_importada_id ? Number(form.marcacao_importada_id) : null, coletor: form.coletor || null }
      await api(`/folha/ponto/ajustes${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); ajustes.carregar(); consultar()
    } catch (e: any) { setErro(e.message) }
  }
  const decidir = async (a: any, aprovar: boolean) => {
    const r = await acaoEstado(`/folha/ponto/ajustes/${a.id}/decidir`, { confirmar: aprovar ? 'Aprovar o ajuste?' : 'Rejeitar o ajuste?', body: { aprovar } }, setErro)
    if (r) { ajustes.carregar(); consultar() }
  }
  const hm = (s: string) => s.slice(11, 16)
  return <>
    <div className="topo"><h1>Ponto eletrônico</h1>{pode('RH_PONTO', 'incluir') && <button className="primario" onClick={() => {
      setErro(''); setForm({ funcionario_id: filtro.funcionario_id, operacao: 'INCLUSAO', data_hora: `${hoje()}T08:00`, tipo: 'ENTRADA', origem: 'MANUAL', coletor: '', marcacao_importada_id: '', justificativa: '' })
    }}>Ajustar marcação</button>}</div>
    <p className="muted">As marcações do relógio (REP, importadas via AFD) não são alteradas: inclusões e desconsiderações ficam registradas com justificativa e aprovação de outro responsável (Portaria 671/2021).</p>
    <div className="filtros">
      <label>Funcionário<select value={filtro.funcionario_id} onChange={e => setFiltro({ ...filtro, funcionario_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
      <label>De<input type="date" value={filtro.inicio} onChange={e => setFiltro({ ...filtro, inicio: e.target.value })} /></label>
      <label>Até<input type="date" value={filtro.fim} onChange={e => setFiltro({ ...filtro, fim: e.target.value })} /></label>
    </div>
    {erro && !form && <div className="erro">{erro}</div>}
    {espelho.length > 0 && <div className="tabela"><table><thead><tr><th>Data</th><th>Escala</th><th>Batidas</th><th className="num">Previsto</th><th className="num">Trabalhado</th><th>Inconsistência</th><th /></tr></thead>
      <tbody>{espelho.map(d => { const r = d.resultado; const inc = r ? [r.falta && 'Falta', r.impar && 'Marcação ímpar', r.atraso && `Atraso ${r.atraso} min`, r.he50 && `HE 50% ${r.he50} min`, r.he100 && `HE 100% ${r.he100} min`, r.intervalo_suprimido && 'Intervalo reduzido', r.interjornada && 'Interjornada < 11h'].filter(Boolean).join(' · ') : ''
        return <tr key={d.data}><td>{dataBR(d.data)} {DIAS_SEMANA[(new Date(`${d.data}T12:00`).getDay() + 6) % 7].slice(0, 3)}{d.feriado ? ' (feriado)' : ''}</td><td>{d.escala ?? '—'}</td>
          <td>{d.marcacoes.map((m: any) => <span key={`${m.fonte}${m.id}`} title={m.justificativa ?? m.coletor ?? ''} style={{ marginRight: 8, textDecoration: m.desconsiderada ? 'line-through' : undefined }}>
            {hm(m.data_hora)}{m.fonte === 'AJUSTE' ? '*' : ''}{m.fonte === 'REP' && !m.desconsiderada && pode('RH_PONTO', 'incluir') &&
              <button className="pequeno" title="Desconsiderar" onClick={() => setForm({ funcionario_id: filtro.funcionario_id, operacao: 'DESCONSIDERACAO', data_hora: '', tipo: 'ENTRADA', origem: 'MANUAL', coletor: '', marcacao_importada_id: m.id, justificativa: '' })}>×</button>}</span>)}</td>
          <td className="num">{r ? num(r.previsto / 60, 2) : ''}</td><td className="num">{r ? num(r.trabalhado / 60, 2) : ''}</td><td>{inc}</td><td /></tr>
      })}</tbody></table></div>}
    {filtro.funcionario_id === '' && <div className="vazio">Selecione o funcionário para ver o espelho de ponto.</div>}
    <h2>Ajustes de marcação</h2>
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Operação</th><th>Data e hora</th><th>Tipo</th><th>Justificativa</th><th>Situação</th><th /></tr></thead>
      <tbody>{ajustes.lista.map(a => <tr key={a.id}><td>{nomeFunc(funcs, a.funcionario_id)}</td><td>{rotulo(a.operacao)}</td><td>{dataBR(a.data_hora)} {String(a.data_hora).slice(11, 16)}</td><td>{rotulo(a.tipo)}</td>
        <td>{a.justificativa}</td><td><Status s={a.status} /></td>
        <td className="acoes">{a.status === 'PENDENTE' && pode('RH_PONTO', 'aprovar') && <><button className="pequeno primario" onClick={() => decidir(a, true)}>Aprovar</button><button className="pequeno perigo" onClick={() => decidir(a, false)}>Rejeitar</button></>}</td></tr>)}</tbody></table>
      {ajustes.lista.length === 0 && <div className="vazio">Nenhum ajuste.</div>}</div>
    {form && <Modal titulo={form.operacao === 'INCLUSAO' ? 'Incluir marcação' : 'Desconsiderar marcação do relógio'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={salvar}>
        <label className="span4">Funcionário<select required value={form.funcionario_id} onChange={e => setForm({ ...form, funcionario_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
        {form.operacao === 'INCLUSAO' && <>
          <label className="span2">Data e horário<input type="datetime-local" required value={form.data_hora} onChange={e => setForm({ ...form, data_hora: e.target.value })} /></label>
          <label className="span1">Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}><option value="ENTRADA">Entrada</option><option value="SAIDA">Saída</option></select></label>
          <label className="span1">Origem<select value={form.origem} onChange={e => setForm({ ...form, origem: e.target.value })}>{['MANUAL', 'REP_P', 'REP_A', 'REP_C'].map(o => <option key={o}>{o}</option>)}</select></label>
          <label className="span2">Identificador do coletor<input value={form.coletor} onChange={e => setForm({ ...form, coletor: e.target.value })} /></label></>}
        {form.operacao === 'DESCONSIDERACAO' && <p className="span4">Marcação importada #{form.marcacao_importada_id}</p>}
        <label className="span4">Justificativa<textarea required minLength={10} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Registrar</button></div>
      </form></Modal>}
  </>
}

// ---- tratamento de ponto (ERP-0206) e banco de horas ----------------------------------------------

export function TratamentoPonto() {
  const { pode } = useAuth()
  const funcs = useFuncionarios()
  const [comp, setComp] = useState({ ano: mesAtual === 1 ? anoAtual - 1 : anoAtual, mes: mesAtual === 1 ? 12 : mesAtual - 1 })
  const aps = useLista(`/folha/ponto/apuracoes?ano=${comp.ano}&mes=${comp.mes}`)
  const [funcCalc, setFuncCalc] = useState('')
  const [det, setDet] = useState<any | null>(null)
  const [banco, setBanco] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const calcular = async () => {
    setErro('')
    try { await api('/folha/ponto/apuracoes', { body: { ...comp, funcionario_id: funcCalc ? Number(funcCalc) : null } }); aps.carregar() } catch (e: any) { setErro(e.message) }
  }
  const acao = async (nome: string, confirmar: string) => {
    const r = await acaoEstado(`/folha/ponto/apuracoes/${det.id}/${nome}`, { confirmar }, setErro)
    if (r) { setDet(r); aps.carregar() }
  }
  const justificar = async (o: any, abonar: boolean) => {
    const j = await pedirTexto(abonar ? 'Justificativa do abono (ex.: atestado)' : 'Justificativa')
    if (!j) return
    try { setDet(await api(`/folha/ponto/apuracoes/${det.id}/justificar`, { body: { ocorrencia_id: o.id, justificativa: j, abonar } })); aps.carregar() } catch (e: any) { setErro(e.message) }
  }
  const verBanco = async (id: number) => { try { setBanco(await api(`/folha/ponto/banco-horas?funcionario_id=${id}`)) } catch (e: any) { setErro(e.message) } }
  return <>
    <div className="topo"><h1>Tratamento de ponto</h1></div>
    <div className="filtros">
      <label>Mês<select value={comp.mes} onChange={e => setComp({ ...comp, mes: Number(e.target.value) })}>{MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
      <label>Ano<input type="number" style={{ width: 90 }} value={comp.ano} onChange={e => setComp({ ...comp, ano: Number(e.target.value) })} /></label>
      <label>Funcionário<select value={funcCalc} onChange={e => setFuncCalc(e.target.value)}><option value="">Todos com escala</option>{opcoesFunc(funcs)}</select></label>
      {pode('RH_APURACAO', 'calcular') && <button className="primario" onClick={calcular}>Apurar / recalcular</button>}
    </div>
    {(erro || aps.erro) && !det && <div className="erro">{erro || aps.erro}</div>}
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th className="num">Jornada esperada</th><th className="num">Trabalhadas</th><th className="num">Faltas</th><th className="num">Atrasos</th>
      <th className="num">HE 50%</th><th className="num">HE 100%</th><th className="num">Noturno</th><th className="num">Banco (saldo)</th><th>Situação</th><th /></tr></thead>
      <tbody>{aps.lista.map(a => <tr key={a.id}><td>{a.matricula} — {a.funcionario}</td><td className="num">{num(a.jornada_esperada)}</td><td className="num">{num(a.horas_trabalhadas)}</td>
        <td className="num">{a.faltas}</td><td className="num">{num(a.atrasos)}</td><td className="num">{num(a.horas_extras_50)}</td><td className="num">{num(a.horas_extras_100)}</td>
        <td className="num">{num(a.adicional_noturno)}</td><td className="num"><button className="pequeno" onClick={() => verBanco(a.funcionario_id)}>{num(a.saldo_banco)}h</button></td><td><Status s={a.status} /></td>
        <td><button className="pequeno" onClick={() => { setErro(''); setDet(a) }}>Tratar</button></td></tr>)}</tbody></table>
      {aps.lista.length === 0 && <div className="vazio">Nenhuma apuração na competência.</div>}</div>
    {det && <Modal largo titulo={`Apuração ${String(det.mes).padStart(2, '0')}/${det.ano} — ${det.funcionario}`} onFechar={() => setDet(null)}>
      {erro && <div className="erro">{erro}</div>}
      <div className="cards">{[['Esperada', det.jornada_esperada], ['Trabalhadas', det.horas_trabalhadas], ['HE 50%', det.horas_extras_50], ['HE 100%', det.horas_extras_100], ['Adicional noturno (h reduzidas)', det.adicional_noturno],
        ['Intervalo suprimido', det.intervalo_suprimido], ['Faltas (dias)', det.faltas], ['DSR perdidos', det.dsr_perdidos], ['Atrasos', det.atrasos], ['Banco: crédito / débito / pago', `${num(det.banco_credito)} / ${num(det.banco_debito)} / ${num(det.banco_pago)}`]]
        .map(([r, v]) => <div key={r as string} className="card kpi"><div className="rotulo">{r}</div><div className="valor">{typeof v === 'number' ? num(v) : v}</div></div>)}</div>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Ocorrência</th><th className="num">Horas</th><th>Justificativa</th><th /></tr></thead>
        <tbody>{det.ocorrencias.map((o: any) => <tr key={o.id}><td>{dataBR(o.data)}</td><td>{rotulo(o.tipo)}{o.abonada ? ' (abonada)' : ''}</td><td className="num">{num(o.horas)}</td><td>{o.justificativa}</td>
          <td className="acoes">{det.status === 'CALCULADA' && pode('RH_APURACAO', 'calcular') && <><button className="pequeno" onClick={() => justificar(o, false)}>Justificar</button>
            {['FALTA', 'ATRASO', 'MARCACAO_IMPAR', 'BANCO_DEBITO'].includes(o.tipo) && !o.abonada && <button className="pequeno" onClick={() => justificar(o, true)}>Abonar</button>}</>}</td></tr>)}</tbody></table>
        {det.ocorrencias.length === 0 && <div className="vazio">Sem ocorrências.</div>}</div>
      <div className="botoes">
        {det.status === 'CALCULADA' && pode('RH_APURACAO', 'aprovar') && <button className="primario" onClick={() => acao('aprovar', 'Aprovar a apuração?')}>Aprovar ajustes</button>}
        {det.status === 'APROVADA' && pode('RH_APURACAO', 'integrar') && <button className="primario" onClick={() => acao('integrar', 'Gerar os lançamentos da folha (horas extras, noturno, faltas, DSR e atrasos)?')}>Integrar na folha</button>}
        {det.status !== 'CALCULADA' && pode('RH_APURACAO', 'reabrir') && <button onClick={() => acao('reabrir', 'Reabrir a apuração? Os lançamentos gerados serão removidos.')}>Reabrir</button>}
      </div></Modal>}
    {banco && <Modal titulo={`Banco de horas — saldo ${num(banco.saldo)}h`} onFechar={() => setBanco(null)}>
      {banco.vencendo_30_dias.length > 0 && <div className="aviso">{banco.vencendo_30_dias.length} crédito(s) vencem em até 30 dias.</div>}
      <div className="tabela"><table><thead><tr><th>Data</th><th>Origem</th><th>Descrição</th><th className="num">Horas</th><th>Validade</th></tr></thead>
        <tbody>{banco.lancamentos.map((l: any) => <tr key={l.id}><td>{dataBR(l.data)}</td><td>{rotulo(l.origem)}</td><td>{l.descricao}</td><td className="num">{num(l.horas)}</td><td>{dataBR(l.validade)}</td></tr>)}</tbody></table></div>
      <div className="botoes"><button onClick={() => setBanco(null)}>Fechar</button></div></Modal>}
  </>
}

// ---- afastamentos e licenças (ERP-0208) ------------------------------------------------------------

const TIPOS_AFAST = ['DOENCA', 'ACIDENTE_TRABALHO', 'MATERNIDADE', 'PATERNIDADE', 'CASAMENTO', 'OBITO', 'DOACAO_SANGUE', 'SERVICO_MILITAR', 'NAO_REMUNERADA', 'SUSPENSAO_DISCIPLINAR']

export function Afastamentos() {
  const { pode } = useAuth()
  const [status, setStatus] = useState('')
  const lista = useLista(`/folha/afastamentos${status ? `?status=${status}` : ''}`)
  const funcs = useFuncionarios()
  const [form, setForm] = useState<any | null>(null)
  const [sub, setSub] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { funcionario_id: Number(form.funcionario_id), tipo: form.tipo, data_inicio: form.data_inicio, previsao_retorno: form.previsao_retorno || null,
        codigo_esocial: form.codigo_esocial || null, numero_beneficio: form.numero_beneficio || null, documento_suporte: form.documento_suporte || null, cid: form.cid || null, motivo: form.motivo }
      await api(`/folha/afastamentos${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const enviarSub = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const { id, acao, ...dados } = sub
      await api(`/folha/afastamentos/${id}/${acao}`, { body: { ...dados, numero_beneficio: dados.numero_beneficio || null } })
      setSub(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const cancelar = async (a: any) => { if (await acaoEstado(`/folha/afastamentos/${a.id}/cancelar`, { motivo: 'Motivo do cancelamento' }, setErro)) lista.carregar() }
  return <>
    <div className="topo"><h1>Afastamentos e licenças</h1>{pode('RH_AFASTAMENTOS', 'incluir') && <button className="primario" onClick={() => { setErro(''); setForm({ funcionario_id: '', tipo: 'DOENCA', data_inicio: hoje(), previsao_retorno: '', codigo_esocial: '', numero_beneficio: '', documento_suporte: '', cid: '', motivo: '' }) }}>Registrar afastamento</button>}</div>
    <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option><option value="ABERTO">Em aberto</option><option value="ENCERRADO">Encerrados</option><option value="CANCELADO">Cancelados</option></select></label></div>
    {erro && !form && !sub && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Tipo</th><th>Início</th><th>Previsão</th><th>Retorno</th><th>eSocial</th><th>Benefício INSS</th><th>Situação</th><th /></tr></thead>
      <tbody>{lista.lista.map(a => <tr key={a.id}><td>{a.matricula} — {a.funcionario}</td><td>{rotulo(a.tipo)}</td><td>{dataBR(a.data_inicio)}</td><td>{dataBR(a.previsao_retorno)}</td><td>{dataBR(a.data_retorno)}</td>
        <td>{a.codigo_esocial ?? ''}</td><td>{a.numero_beneficio ?? ''}</td><td><Status s={a.status} /></td>
        <td className="acoes">{a.status === 'ABERTO' && <>
          {pode('RH_AFASTAMENTOS', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setForm({ ...a, previsao_retorno: a.previsao_retorno ?? '', codigo_esocial: a.codigo_esocial ?? '', numero_beneficio: a.numero_beneficio ?? '', documento_suporte: a.documento_suporte ?? '', cid: a.cid ?? '' }) }}>Editar</button>}
          {pode('RH_AFASTAMENTOS', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setSub({ id: a.id, acao: 'prorrogar', data: hoje(), novo_retorno: '', justificativa: '' }) }}>Prorrogar</button>}
          {pode('RH_AFASTAMENTOS', 'encerrar') && <button className="pequeno primario" onClick={() => { setErro(''); setSub({ id: a.id, acao: 'encerrar', data_retorno: hoje(), numero_beneficio: a.numero_beneficio ?? '' }) }}>Encerrar</button>}</>}
          {a.status !== 'CANCELADO' && pode('RH_AFASTAMENTOS', 'cancelar') && <button className="pequeno perigo" onClick={() => cancelar(a)}>Cancelar</button>}</td></tr>)}</tbody></table>
      {lista.lista.length === 0 && <div className="vazio">Nenhum afastamento.</div>}</div>
    {form && <Modal largo titulo={form.id ? 'Editar afastamento' : 'Registrar afastamento'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Identificação e operação</h3><div className="form">
        <label className="span2">Funcionário<select required disabled={!!form.id} value={form.funcionario_id} onChange={e => setForm({ ...form, funcionario_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
        <label className="span2">Tipo<select disabled={!!form.id} value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{TIPOS_AFAST.map(t => <option key={t} value={t}>{rotulo(t)}</option>)}</select></label>
        <label className="span1">Data de início<input type="date" required value={form.data_inicio} onChange={e => setForm({ ...form, data_inicio: e.target.value })} /></label>
        <label className="span1">Previsão de retorno<input type="date" value={form.previsao_retorno} onChange={e => setForm({ ...form, previsao_retorno: e.target.value })} /></label>
        <label className="span1">Código eSocial (Tabela 18)<input maxLength={2} value={form.codigo_esocial} placeholder="automático" onChange={e => setForm({ ...form, codigo_esocial: e.target.value })} /></label>
        <label className="span1">Benefício previdenciário<input value={form.numero_beneficio} onChange={e => setForm({ ...form, numero_beneficio: e.target.value })} /></label>
        <label className="span1">CID<input value={form.cid} onChange={e => setForm({ ...form, cid: e.target.value })} /></label>
      </div><h3>Arquivos e evidências</h3><div className="form">
        <label className="span4">Documento de suporte (atestado, CAT, certidão)<input value={form.documento_suporte} onChange={e => setForm({ ...form, documento_suporte: e.target.value })} /></label>
      </div><h3>Processo e aprovação</h3><div className="form">
        <label className="span4">Motivo<textarea required minLength={10} value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
      </div>
      {form.prorrogacoes?.length > 0 && <div className="form"><Grade titulo="Prorrogações" somenteLeitura linhas={form.prorrogacoes.map((p: any) => ({ ...p, data: dataBR(p.data), novo_retorno: dataBR(p.novo_retorno) }))}
        colunas={[{ campo: 'data', rotulo: 'Data' }, { campo: 'novo_retorno', rotulo: 'Novo retorno' }, { campo: 'justificativa', rotulo: 'Justificativa' }]} onChange={() => undefined} nova={() => ({})} /></div>}
      <div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
    {sub && <Modal estreito titulo={sub.acao === 'prorrogar' ? 'Prorrogar afastamento' : 'Encerrar afastamento (retorno ao trabalho)'} onFechar={() => setSub(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={enviarSub}>
        {sub.acao === 'prorrogar' ? <>
          <label className="span2">Data<input type="date" required value={sub.data} onChange={e => setSub({ ...sub, data: e.target.value })} /></label>
          <label className="span2">Novo retorno<input type="date" required value={sub.novo_retorno} onChange={e => setSub({ ...sub, novo_retorno: e.target.value })} /></label>
          <label className="span4">Justificativa<textarea required minLength={10} value={sub.justificativa} onChange={e => setSub({ ...sub, justificativa: e.target.value })} /></label></> : <>
          <label className="span2">Data de retorno<input type="date" required value={sub.data_retorno} onChange={e => setSub({ ...sub, data_retorno: e.target.value })} /></label>
          <label className="span2">Benefício INSS (acima de 15 dias)<input value={sub.numero_beneficio} onChange={e => setSub({ ...sub, numero_beneficio: e.target.value })} /></label></>}
        <div className="span4 botoes"><button type="button" onClick={() => setSub(null)}>Cancelar</button><button className="primario">Confirmar</button></div>
      </form></Modal>}
  </>
}

// ---- benefícios (ERP-0209) -----------------------------------------------------------------------

const TIPOS_BEN = ['VALE_TRANSPORTE', 'VALE_REFEICAO', 'VALE_ALIMENTACAO', 'PLANO_SAUDE', 'PLANO_ODONTO', 'SEGURO_VIDA', 'AUXILIO_CRECHE']
const PARENTESCOS: [string, string][] = ['CONJUGE', 'COMPANHEIRO', 'FILHO', 'ENTEADO', 'PAI', 'MAE', 'OUTRO'].map(p => [p, rotulo(p)])

export function Beneficios() {
  const { pode } = useAuth()
  const funcs = useFuncionarios()
  const [func, setFunc] = useState('')
  const lista = useLista(`/folha/beneficios${func ? `?funcionario_id=${func}` : ''}`)
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ...form, funcionario_id: Number(form.funcionario_id), competencia_inicio: `${form.competencia_inicio.slice(0, 7)}-01`, fim: form.fim || null,
        valor_empresa: Number(form.valor_empresa || 0), valor_empregado: Number(form.valor_empregado || 0), operadora: form.operadora || null,
        beneficiarios: form.beneficiarios.map((b: any) => ({ ...b, cpf: b.cpf || null, valor: Number(b.valor || 0) })) }
      await api(`/folha/beneficios${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const encerrar = async (b: any) => {
    const fim = await pedirTexto('Data de término (aaaa-mm-dd)', hoje())
    if (!fim) return
    if (await acaoEstado(`/folha/beneficios/${b.id}/encerrar`, { body: { fim } }, setErro)) lista.carregar()
  }
  const total = form ? Number(form.valor_empregado || 0) + form.beneficiarios.reduce((s: number, b: any) => s + Number(b.valor || 0), 0) : 0
  return <>
    <div className="topo"><h1>Benefícios</h1>{pode('RH_BENEFICIOS', 'incluir') && <button className="primario" onClick={() => { setErro(''); setForm({ funcionario_id: func, tipo: 'PLANO_SAUDE', operadora: '', plano: '', competencia_inicio: `${hoje().slice(0, 7)}-01`, fim: '', valor_empresa: '', valor_empregado: '', beneficiarios: [] }) }}>Novo benefício</button>}</div>
    <div className="filtros"><label>Funcionário<select value={func} onChange={e => setFunc(e.target.value)}><option value="">Todos</option>{opcoesFunc(funcs)}</select></label></div>
    {erro && !form && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Tipo</th><th>Plano</th><th>Início</th><th>Fim</th><th className="num">Empresa</th><th className="num">Desconto mensal</th><th>Situação</th><th /></tr></thead>
      <tbody>{lista.lista.map(b => <tr key={b.id}><td>{b.funcionario}</td><td>{rotulo(b.tipo)}</td><td>{b.operadora ? `${b.operadora} — ` : ''}{b.plano}</td><td>{dataBR(b.competencia_inicio)}</td><td>{dataBR(b.fim)}</td>
        <td className="num">{brl(b.valor_empresa)}</td><td className="num">{brl(b.desconto_mensal)}</td><td><Status s={b.status} /></td>
        <td className="acoes">{b.status === 'ATIVO' && <>{pode('RH_BENEFICIOS', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setForm({ ...b, operadora: b.operadora ?? '', fim: b.fim ?? '', beneficiarios: b.beneficiarios.map((x: any) => ({ ...x, cpf: x.cpf ?? '' })) }) }}>Editar</button>}
          {pode('RH_BENEFICIOS', 'encerrar') && <button className="pequeno perigo" onClick={() => encerrar(b)}>Encerrar</button>}</>}</td></tr>)}</tbody></table>
      {lista.lista.length === 0 && <div className="vazio">Nenhum benefício.</div>}</div>
    {form && <Modal largo titulo={form.id ? 'Editar benefício' : 'Novo benefício'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Identificação e operação</h3><div className="form">
        <label className="span2">Funcionário<select required disabled={!!form.id} value={form.funcionario_id} onChange={e => setForm({ ...form, funcionario_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
        <label className="span2">Tipo de benefício<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{TIPOS_BEN.map(t => <option key={t} value={t}>{rotulo(t)}</option>)}</select></label>
        <label className="span2">Operadora<input value={form.operadora} onChange={e => setForm({ ...form, operadora: e.target.value })} /></label>
        <label className="span2">Plano<input required value={form.plano} onChange={e => setForm({ ...form, plano: e.target.value })} /></label>
        <label className="span1">Competência de início<input type="month" required value={form.competencia_inicio.slice(0, 7)} onChange={e => setForm({ ...form, competencia_inicio: `${e.target.value}-01` })} /></label>
        <label className="span1">Fim<input type="date" value={form.fim} onChange={e => setForm({ ...form, fim: e.target.value })} /></label>
      </div><h3>Valores e cálculos</h3><div className="form">
        <label className="span1">Valor empresa (custo)<input type="number" step="0.01" required value={form.valor_empresa} onChange={e => setForm({ ...form, valor_empresa: e.target.value })} /></label>
        <label className="span1">Valor empregado (titular){form.tipo === 'VALE_TRANSPORTE' && ' — calculado (6%)'}<input type="number" step="0.01" disabled={form.tipo === 'VALE_TRANSPORTE'} value={form.valor_empregado} onChange={e => setForm({ ...form, valor_empregado: e.target.value })} /></label>
        <p className="span2 muted">Desconto mensal total: {brl(total)}{['VALE_REFEICAO', 'VALE_ALIMENTACAO'].includes(form.tipo) && ' · PAT: participação do trabalhador limitada a 20% do custo.'}</p>
        {['PLANO_SAUDE', 'PLANO_ODONTO', 'SEGURO_VIDA'].includes(form.tipo) && <Grade titulo="Beneficiários" linhas={form.beneficiarios} onChange={l => setForm({ ...form, beneficiarios: l })}
          nova={() => ({ nome: '', cpf: '', parentesco: 'FILHO', valor: 0 })}
          colunas={[{ campo: 'nome', rotulo: 'Nome' }, { campo: 'cpf', rotulo: 'CPF' }, { campo: 'parentesco', rotulo: 'Parentesco', tipo: 'select', opcoes: PARENTESCOS }, { campo: 'valor', rotulo: 'Valor (desconto)', tipo: 'number' }]} />}
      </div><div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
  </>
}

// ---- 13º salário (ERP-0213) -------------------------------------------------------------------------

export function DecimoTerceiro() {
  const { pode } = useAuth()
  const [ano, setAno] = useState(anoAtual)
  const lista = useLista(`/folha/decimo-terceiro?ano=${ano}`)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const complementar = async () => {
    if (!(await confirmar(`Calcular a folha complementar do 13º de ${ano} (competência 01/${ano + 1}, pagamento até 10/01)?`))) return
    setErro('')
    try { await api('/folha/folhas', { body: { ano: ano + 1, mes: 1, tipo: 'DECIMO_COMPL' } }); lista.carregar(); await avisar('Folha complementar calculada. Feche-a em Cálculo da folha.') } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>13º salário</h1>{pode('RH_FOLHA', 'calcular') && <button className="primario" onClick={complementar}>Calcular complemento (diferença de médias)</button>}</div>
    <div className="filtros"><label>Ano<input type="number" style={{ width: 90 }} value={ano} onChange={e => setAno(Number(e.target.value))} /></label></div>
    {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th className="num">Avos</th><th className="num">Base</th><th className="num">Médias variáveis</th><th className="num">Integral previsto</th>
      <th className="num">Adiantamento</th><th className="num">INSS</th><th className="num">IRRF</th><th className="num">Líquido pago</th><th /></tr></thead>
      <tbody>{lista.lista.map(d => <tr key={d.funcionario_id}><td>{d.matricula} — {d.nome}</td><td className="num">{d.avos}/12</td><td className="num">{brl(d.base_calculo)}</td><td className="num">{brl(d.variaveis_medias)}</td>
        <td className="num">{brl(d.integral_previsto)}</td><td className="num">{brl(d.adiantamento)}</td><td className="num">{brl(d.inss)}</td><td className="num">{brl(d.irrf)}</td><td className="num">{brl(d.valor_liquido)}</td>
        <td><button className="pequeno" onClick={() => setDet(d)}>Parcelas</button></td></tr>)}</tbody></table>
      {lista.lista.length === 0 && <div className="vazio">Nenhum funcionário no ano.</div>}</div>
    {det && <Modal titulo={`13º ${det.ano} — ${det.nome}`} onFechar={() => setDet(null)}>
      <Grade titulo="Parcelas" somenteLeitura onChange={() => undefined} nova={() => ({})}
        linhas={det.parcelas.map((p: any) => ({ tipo: rotulo(p.tipo), vencimento: dataBR(p.vencimento), bruto: brl(p.bruto), desconto: brl(p.desconto), liquido: brl(p.liquido) }))}
        colunas={[{ campo: 'tipo', rotulo: 'Tipo' }, { campo: 'vencimento', rotulo: 'Vencimento' }, { campo: 'bruto', rotulo: 'Bruto' }, { campo: 'desconto', rotulo: 'Desconto' }, { campo: 'liquido', rotulo: 'Líquido' }]} />
      <div className="botoes"><button onClick={() => setDet(null)}>Fechar</button></div></Modal>}
  </>
}

// ---- eventos eSocial (ERP-0215) ---------------------------------------------------------------------

export function ESocial() {
  const { pode } = useAuth()
  const [filtro, setFiltro] = useState({ status: '', tipo: '' })
  const lista = useLista(`/folha/esocial/eventos?${new URLSearchParams(Object.entries(filtro).filter(([, v]) => v)).toString()}`)
  const [sel, setSel] = useState<number[]>([])
  const [det, setDet] = useState<any | null>(null)
  const [ret, setRet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const abrir = async (id: number) => { setErro(''); try { setDet(await api(`/folha/esocial/eventos/${id}`)) } catch (e: any) { setErro(e.message) } }
  const transmitir = async () => {
    if (!sel.length || !(await confirmar(`Transmitir ${sel.length} evento(s) em lote?`))) return
    setErro('')
    try { const r = await api('/folha/esocial/transmitir', { body: { eventos: sel } }); await avisar(`Lote ${r.lote} gerado.`); setSel([]); lista.carregar() } catch (e: any) { setErro(e.message) }
  }
  const registrar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try { setDet(await api(`/folha/esocial/eventos/${det.id}/retorno`, { body: { ...ret, recibo: ret.recibo || null } })); setRet(null); lista.carregar() } catch (e: any) { setErro(e.message) }
  }
  const acao = async (nome: string, confirmar: string) => {
    const r = await acaoEstado(`/folha/esocial/eventos/${det.id}/${nome}`, { confirmar }, setErro)
    if (r) { setDet(r); lista.carregar() }
  }
  return <>
    <div className="topo"><h1>Eventos do eSocial</h1>{pode('RH_ESOCIAL', 'transmitir') && <button className="primario" disabled={!sel.length} onClick={transmitir}>Transmitir selecionados ({sel.length})</button>}</div>
    <div className="filtros">
      <label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="">Todas</option>{['PENDENTE', 'ENVIADO', 'PROCESSADO', 'REJEITADO', 'RETIFICADO', 'EXCLUIDO'].map(s => <option key={s} value={s}>{rotulo(s)}</option>)}</select></label>
      <label>Evento<select value={filtro.tipo} onChange={e => setFiltro({ ...filtro, tipo: e.target.value })}><option value="">Todos</option>{['S-1200', 'S-1298', 'S-1299', 'S-2200', 'S-2206', 'S-2220', 'S-2230', 'S-2240', 'S-2299', 'S-3000'].map(s => <option key={s}>{s}</option>)}</select></label>
    </div>
    {(erro || lista.erro) && !det && <div className="erro">{erro || lista.erro}</div>}
    <div className="tabela"><table><thead><tr><th /><th>Evento</th><th>Descrição</th><th>Trabalhador</th><th>Competência</th><th>Lote</th><th>Recibo</th><th>Situação</th><th /></tr></thead>
      <tbody>{lista.lista.map(e => <tr key={e.id}><td>{['PENDENTE', 'REJEITADO'].includes(e.status) && <input type="checkbox" checked={sel.includes(e.id)} onChange={x => setSel(x.target.checked ? [...sel, e.id] : sel.filter(i => i !== e.id))} />}</td>
        <td>{e.tipo}</td><td>{e.descricao}</td><td>{e.trabalhador_cpf ?? ''}</td><td>{e.competencia ? e.competencia.slice(0, 7) : ''}</td><td>{e.lote ?? ''}</td><td>{e.recibo ?? ''}</td><td><Status s={e.status} /></td>
        <td><button className="pequeno" onClick={() => abrir(e.id)}>Abrir</button></td></tr>)}</tbody></table>
      {lista.lista.length === 0 && <div className="vazio">Nenhum evento.</div>}</div>
    {det && !ret && <Modal largo titulo={`${det.tipo} — ${det.descricao}`} onFechar={() => setDet(null)}>
      {erro && <div className="erro">{erro}</div>}
      <p>Empregador {det.empregador} · Identificador {det.identificador} · Leiaute {det.versao_leiaute} · <Status s={det.status} />{det.retificado_id ? ` · Retifica o evento #${det.retificado_id}` : ''}</p>
      <h3>XML gerado</h3><pre style={{ maxHeight: 260, overflow: 'auto', whiteSpace: 'pre-wrap', fontSize: 12 }}>{det.xml}</pre>
      <Grade titulo="Retornos do eSocial" somenteLeitura onChange={() => undefined} nova={() => ({})} linhas={det.retornos.map((r: any) => ({ ...r, data: dataBR(r.data) }))}
        colunas={[{ campo: 'codigo', rotulo: 'Código' }, { campo: 'mensagem', rotulo: 'Mensagem' }, { campo: 'recibo', rotulo: 'Recibo' }, { campo: 'data', rotulo: 'Data' }]} />
      <div className="botoes">
        {det.status === 'ENVIADO' && pode('RH_ESOCIAL', 'transmitir') && <button className="primario" onClick={() => setRet({ codigo: '201', mensagem: 'Sucesso', recibo: '' })}>Registrar retorno</button>}
        {det.status === 'PROCESSADO' && pode('RH_ESOCIAL', 'retificar') && <><button onClick={() => acao('retificar', 'Gerar evento de retificação?')}>Retificar</button>
          <button className="perigo" onClick={() => acao('excluir', 'Gerar o S-3000 de exclusão deste evento?')}>Excluir (S-3000)</button></>}
      </div></Modal>}
    {ret && <Modal estreito titulo="Retorno do processamento" onFechar={() => setRet(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={registrar}>
        <label className="span1">Código<input required pattern="\d{3}" value={ret.codigo} onChange={e => setRet({ ...ret, codigo: e.target.value })} /></label>
        <label className="span3">Recibo (obrigatório no sucesso)<input value={ret.recibo} onChange={e => setRet({ ...ret, recibo: e.target.value })} /></label>
        <label className="span4">Mensagem<textarea required value={ret.mensagem} onChange={e => setRet({ ...ret, mensagem: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setRet(null)}>Cancelar</button><button className="primario">Registrar</button></div>
      </form></Modal>}
  </>
}

// ---- SST e medicina do trabalho (ERP-0216) -------------------------------------------------------------

const TIPOS_EXAME = ['ADMISSIONAL', 'PERIODICO', 'RETORNO_TRABALHO', 'MUDANCA_RISCO', 'MONITORACAO', 'DEMISSIONAL']

export function SST() {
  const { pode } = useAuth()
  const funcs = useFuncionarios('')
  const [func, setFunc] = useState('')
  const lista = useLista(`/folha/sst/exames${func ? `?funcionario_id=${func}` : ''}`)
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ...form, funcionario_id: Number(form.funcionario_id), riscos_ocupacionais: form.riscos_ocupacionais || null, epi_entregue: form.epi_entregue || null,
        evento_sst: form.evento_sst || null, riscos: form.riscos.map((r: any) => ({ ...r, epi: r.epi || null })) }
      await api(`/folha/sst/exames${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const cancelar = async (x: any) => { if (await acaoEstado(`/folha/sst/exames/${x.id}/cancelar`, { motivo: 'Motivo do cancelamento do exame' }, setErro)) lista.carregar() }
  return <>
    <div className="topo"><h1>SST e medicina do trabalho</h1>{pode('RH_SST', 'incluir') && <button className="primario" onClick={() => {
      setErro(''); setForm({ funcionario_id: func, tipo_exame: 'PERIODICO', numero_aso: '', data_exame: hoje(), medico_nome: '', medico_crm: '', resultado: 'APTO', riscos_ocupacionais: '', epi_entregue: '', evento_sst: '', riscos: [] })
    }}>Registrar ASO</button>}</div>
    <div className="filtros"><label>Trabalhador<select value={func} onChange={e => setFunc(e.target.value)}><option value="">Todos</option>{opcoesFunc(funcs)}</select></label></div>
    {erro && !form && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Trabalhador</th><th>Exame</th><th>ASO</th><th>Data</th><th>Médico</th><th>Resultado</th><th>Validade</th><th>Situação</th><th /></tr></thead>
      <tbody>{lista.lista.map(x => <tr key={x.id}><td>{x.funcionario}</td><td>{rotulo(x.tipo_exame)}</td><td>{x.numero_aso}</td><td>{dataBR(x.data_exame)}</td><td>{x.medico_nome} ({x.medico_crm})</td>
        <td>{rotulo(x.resultado)}</td><td className={x.validade && x.validade < hoje() ? 'erro' : ''}>{dataBR(x.validade)}</td><td><Status s={x.status} /></td>
        <td className="acoes">{x.status === 'VALIDO' && <>{pode('RH_SST', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setForm({ ...x, riscos_ocupacionais: x.riscos_ocupacionais ?? '', epi_entregue: x.epi_entregue ?? '', evento_sst: x.evento_sst ?? '', riscos: x.riscos.map((r: any) => ({ ...r, epi: r.epi ?? '' })) }) }}>Editar</button>}
          {pode('RH_SST', 'excluir') && <button className="pequeno perigo" onClick={() => cancelar(x)}>Cancelar</button>}</>}</td></tr>)}</tbody></table>
      {lista.lista.length === 0 && <div className="vazio">Nenhum exame.</div>}</div>
    {form && <Modal largo titulo={form.id ? 'Editar ASO' : 'Registrar ASO'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Identificação e operação</h3><div className="form">
        <label className="span2">Trabalhador<select required disabled={!!form.id} value={form.funcionario_id} onChange={e => setForm({ ...form, funcionario_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
        <label className="span1">Tipo de exame<select value={form.tipo_exame} onChange={e => setForm({ ...form, tipo_exame: e.target.value })}>{TIPOS_EXAME.map(t => <option key={t} value={t}>{rotulo(t)}</option>)}</select></label>
        <label className="span1">ASO nº<input required value={form.numero_aso} onChange={e => setForm({ ...form, numero_aso: e.target.value })} /></label>
        <label className="span1">Data do exame<input type="date" required value={form.data_exame} onChange={e => setForm({ ...form, data_exame: e.target.value })} /></label>
        <label className="span1">Médico responsável<input required value={form.medico_nome} onChange={e => setForm({ ...form, medico_nome: e.target.value })} /></label>
        <label className="span1">CRM (número/UF)<input required placeholder="123456/SP" value={form.medico_crm} onChange={e => setForm({ ...form, medico_crm: e.target.value })} /></label>
        <label className="span1">Resultado<select value={form.resultado} onChange={e => setForm({ ...form, resultado: e.target.value })}><option value="APTO">Apto</option><option value="APTO_RESTRICAO">Apto com restrição</option><option value="INAPTO">Inapto</option></select></label>
        <label className="span2">Riscos ocupacionais<input value={form.riscos_ocupacionais} onChange={e => setForm({ ...form, riscos_ocupacionais: e.target.value })} /></label>
        <label className="span2">EPI entregue<input value={form.epi_entregue} onChange={e => setForm({ ...form, epi_entregue: e.target.value })} /></label>
        <label className="span2">Evento SST<input value={form.evento_sst} onChange={e => setForm({ ...form, evento_sst: e.target.value })} /></label>
        <p className="span2 muted">Validade calculada pela NR-7: anual (menor de 18, maior de 45 ou exposto a riscos) ou bienal.</p>
        <Grade titulo="Riscos" linhas={form.riscos} onChange={l => setForm({ ...form, riscos: l })} nova={() => ({ agente: '', exposicao: '', epi: '', medida_controle: '' })}
          colunas={[{ campo: 'agente', rotulo: 'Agente' }, { campo: 'exposicao', rotulo: 'Exposição' }, { campo: 'epi', rotulo: 'EPI' }, { campo: 'medida_controle', rotulo: 'Medida de controle' }]} />
      </div><div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
  </>
}

// ---- treinamentos (ERP-0217) ------------------------------------------------------------------------

export function Treinamentos() {
  const { pode } = useAuth()
  const lista = useLista('/folha/treinamentos')
  const funcs = useFuncionarios()
  const fornecedores = useCadastro('/cadastros/parceiros')
  const [form, setForm] = useState<any | null>(null)
  const [pres, setPres] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { curso: form.curso, norma: form.norma || null, fornecedor_id: form.fornecedor_id ? Number(form.fornecedor_id) : null, instrutor: form.instrutor || null,
        data_inicio: form.data_inicio, data_fim: form.data_fim, carga_horaria: Number(form.carga_horaria), validade_meses: form.validade_meses ? Number(form.validade_meses) : null,
        nota_minima: Number(form.nota_minima), frequencia_minima: Number(form.frequencia_minima), custo: Number(form.custo || 0) }
      await api(`/folha/treinamentos${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const salvarPres = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      await api(`/folha/treinamentos/${pres.id}/presencas`, { method: 'PUT', body: { presencas: pres.presencas.map((p: any) => ({ funcionario_id: Number(p.funcionario_id), data: p.data, status: p.status, nota: p.nota === '' || p.nota === null ? null : Number(p.nota) })) } })
      setPres(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const concluir = async (t: any) => {
    const r = await pedirTexto('Resultado da avaliação de reação (opcional)', '')
    if (r === null) return
    const res = await acaoEstado(`/folha/treinamentos/${t.id}/concluir`, { body: { resultado_avaliacao: r || null } }, setErro)
    if (res) { lista.carregar(); setDet(res) }
  }
  const cancelar = async (t: any) => { if (await acaoEstado(`/folha/treinamentos/${t.id}/cancelar`, { motivo: 'Motivo do cancelamento' }, setErro)) lista.carregar() }
  return <>
    <div className="topo"><h1>Treinamentos</h1>{pode('RH_TREINAMENTOS', 'incluir') && <button className="primario" onClick={() => {
      setErro(''); setForm({ curso: '', norma: '', fornecedor_id: '', instrutor: '', data_inicio: hoje(), data_fim: hoje(), carga_horaria: 8, validade_meses: '', nota_minima: 7, frequencia_minima: 75, custo: 0 })
    }}>Novo treinamento</button>}</div>
    {erro && !form && !pres && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Curso</th><th>Norma</th><th>Período</th><th className="num">Carga</th><th className="num">Participantes</th><th className="num">Custo</th><th>Situação</th><th /></tr></thead>
      <tbody>{lista.lista.map(t => <tr key={t.id}><td>{t.curso}</td><td>{t.norma ?? ''}</td><td>{dataBR(t.data_inicio)} a {dataBR(t.data_fim)}</td><td className="num">{num(t.carga_horaria)}h</td>
        <td className="num">{t.participantes}</td><td className="num">{brl(t.custo)}</td><td><Status s={t.status} /></td>
        <td className="acoes">{['PLANEJADO', 'EM_ANDAMENTO'].includes(t.status) && <>
          {pode('RH_TREINAMENTOS', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setForm({ ...t, norma: t.norma ?? '', fornecedor_id: t.fornecedor_id ?? '', instrutor: t.instrutor ?? '', validade_meses: t.validade_meses ?? '' }) }}>Editar</button>}
          {pode('RH_TREINAMENTOS', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setPres({ id: t.id, curso: t.curso, presencas: t.presencas.map((p: any) => ({ ...p, nota: p.nota ?? '' })) }) }}>Presenças</button>}
          {t.status === 'EM_ANDAMENTO' && pode('RH_TREINAMENTOS', 'concluir') && <button className="pequeno primario" onClick={() => concluir(t)}>Concluir</button>}
          {pode('RH_TREINAMENTOS', 'cancelar') && <button className="pequeno perigo" onClick={() => cancelar(t)}>Cancelar</button>}</>}
          {t.status === 'CONCLUIDO' && <button className="pequeno" onClick={() => setDet(t)}>Resultados</button>}</td></tr>)}</tbody></table>
      {lista.lista.length === 0 && <div className="vazio">Nenhum treinamento.</div>}</div>
    {form && <Modal largo titulo={form.id ? 'Editar treinamento' : 'Novo treinamento'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Identificação e operação</h3><div className="form">
        <label className="span2">Curso<input required value={form.curso} onChange={e => setForm({ ...form, curso: e.target.value })} /></label>
        <label className="span1">Norma (NR)<input value={form.norma} placeholder="NR-35" onChange={e => setForm({ ...form, norma: e.target.value })} /></label>
        <label className="span1">Instrutor<input value={form.instrutor} onChange={e => setForm({ ...form, instrutor: e.target.value })} /></label>
        <label className="span2">Fornecedor do treinamento<select value={form.fornecedor_id} onChange={e => setForm({ ...form, fornecedor_id: e.target.value })}><option value="" />{fornecedores.filter(p => p.eh_fornecedor).map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label className="span1">Início<input type="date" required value={form.data_inicio} onChange={e => setForm({ ...form, data_inicio: e.target.value })} /></label>
        <label className="span1">Conclusão<input type="date" required value={form.data_fim} onChange={e => setForm({ ...form, data_fim: e.target.value })} /></label>
        <label className="span1">Carga horária<input type="number" step="0.5" required value={form.carga_horaria} onChange={e => setForm({ ...form, carga_horaria: e.target.value })} /></label>
        <label className="span1">Custo<input type="number" step="0.01" value={form.custo} onChange={e => setForm({ ...form, custo: e.target.value })} /></label>
      </div><h3>Arquivos e evidências · Processo e aprovação</h3><div className="form">
        <label className="span1">Validade do certificado (meses)<input type="number" min={1} value={form.validade_meses} onChange={e => setForm({ ...form, validade_meses: e.target.value })} /></label>
        <label className="span1">Nota mínima<input type="number" step="0.1" min={0} max={10} value={form.nota_minima} onChange={e => setForm({ ...form, nota_minima: e.target.value })} /></label>
        <label className="span1">Frequência mínima (%)<input type="number" min={1} max={100} value={form.frequencia_minima} onChange={e => setForm({ ...form, frequencia_minima: e.target.value })} /></label>
      </div><div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
    {pres && <Modal largo titulo={`Presenças — ${pres.curso}`} onFechar={() => setPres(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvarPres}><div className="form"><Grade titulo="Presenças" linhas={pres.presencas} onChange={l => setPres({ ...pres, presencas: l })} nova={() => ({ funcionario_id: '', data: hoje(), status: 'PRESENTE', nota: '' })}
        colunas={[{ campo: 'funcionario_id', rotulo: 'Funcionário', tipo: 'select', opcoes: funcs.map(f => [String(f.id), `${f.matricula} — ${f.nome}`]) }, { campo: 'data', rotulo: 'Data', tipo: 'date' },
          { campo: 'status', rotulo: 'Status', tipo: 'select', opcoes: [['PRESENTE', 'Presente'], ['AUSENTE', 'Ausente'], ['JUSTIFICADO', 'Justificado']] }, { campo: 'nota', rotulo: 'Nota', tipo: 'number' }]} /></div>
        <div className="botoes"><button type="button" onClick={() => setPres(null)}>Cancelar</button><button className="primario">Salvar presenças</button></div></form></Modal>}
    {det && <Modal titulo={`Resultados — ${det.curso}`} onFechar={() => setDet(null)}>
      {det.resultado_avaliacao && <p className="muted">{det.resultado_avaliacao}</p>}
      <Grade titulo="Participantes" somenteLeitura onChange={() => undefined} nova={() => ({})}
        linhas={det.resultados.map((r: any) => ({ nome: r.nome, frequencia: `${num(r.frequencia)}%`, nota: r.nota ?? '—', resultado: rotulo(r.resultado), certificado: dataBR(r.certificado_validade) }))}
        colunas={[{ campo: 'nome', rotulo: 'Funcionário' }, { campo: 'frequencia', rotulo: 'Frequência' }, { campo: 'nota', rotulo: 'Nota' }, { campo: 'resultado', rotulo: 'Resultado' }, { campo: 'certificado', rotulo: 'Certificado válido até' }]} />
      <div className="botoes"><button onClick={() => setDet(null)}>Fechar</button></div></Modal>}
  </>
}

// ---- avaliação de desempenho (ERP-0218) ---------------------------------------------------------------

export function Desempenho() {
  const { pode } = useAuth()
  const [ciclo, setCiclo] = useState('')
  const lista = useLista(`/folha/avaliacoes${ciclo ? `?ciclo=${encodeURIComponent(ciclo)}` : ''}`)
  const funcs = useFuncionarios()
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const soma = form ? form.competencias.reduce((s: number, c: any) => s + Number(c.peso || 0), 0) : 0
  const nota = form ? form.competencias.reduce((s: number, c: any) => s + Number(c.peso || 0) * Number(c.nota || 0), 0) / 100 : 0
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      const body = { ciclo: form.ciclo, funcionario_id: Number(form.funcionario_id), gestor_avaliador: form.gestor_avaliador, metas: form.metas, prazo_metas: form.prazo_metas,
        feedback: form.feedback ?? '', plano_desenvolvimento: form.plano_desenvolvimento || null,
        competencias: form.competencias.map((c: any) => ({ item: c.item, peso: Number(c.peso), nota: Number(c.nota), evidencia: c.evidencia || null })) }
      await api(`/folha/avaliacoes${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const acao = async (a: any, nome: string, opcoes: any) => { if (await acaoEstado(`/folha/avaliacoes/${a.id}/${nome}`, opcoes, setErro)) lista.carregar() }
  return <>
    <div className="topo"><h1>Avaliação de desempenho</h1>{pode('RH_DESEMPENHO', 'incluir') && <button className="primario" onClick={() => {
      setErro(''); setForm({ ciclo: ciclo || String(anoAtual), funcionario_id: '', gestor_avaliador: '', metas: '', prazo_metas: `${anoAtual}-12-31`, feedback: '', plano_desenvolvimento: '',
        competencias: [{ item: 'Resultados e metas', peso: 40, nota: '', evidencia: '' }, { item: 'Trabalho em equipe', peso: 30, nota: '', evidencia: '' }, { item: 'Conhecimento técnico', peso: 30, nota: '', evidencia: '' }] })
    }}>Nova avaliação</button>}</div>
    <div className="filtros"><label>Ciclo<input value={ciclo} placeholder="ex.: 2026" onChange={e => setCiclo(e.target.value)} /></label></div>
    {erro && !form && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Ciclo</th><th>Funcionário</th><th>Avaliador</th><th className="num">Nota final</th><th>Classificação</th><th>Situação</th><th /></tr></thead>
      <tbody>{lista.lista.map(a => <tr key={a.id}><td>{a.ciclo}</td><td>{a.funcionario}</td><td>{a.gestor_avaliador}</td><td className="num">{a.nota_final != null ? num(a.nota_final) : ''}</td><td>{a.classificacao}</td><td><Status s={a.status} /></td>
        <td className="acoes">{a.status === 'RASCUNHO' && <>{pode('RH_DESEMPENHO', 'alterar') && <button className="pequeno" onClick={() => { setErro(''); setForm({ ...a, plano_desenvolvimento: a.plano_desenvolvimento ?? '', competencias: a.competencias.map((c: any) => ({ ...c, evidencia: c.evidencia ?? '' })) }) }}>Editar</button>}
          {pode('RH_DESEMPENHO', 'concluir') && <button className="pequeno primario" onClick={() => acao(a, 'concluir', { confirmar: 'Concluir a avaliação? Ela ficará disponível ao colaborador no portal.' })}>Concluir</button>}</>}
          {['RASCUNHO', 'CONCLUIDA'].includes(a.status) && pode('RH_DESEMPENHO', 'cancelar') && <button className="pequeno perigo" onClick={() => acao(a, 'cancelar', { motivo: 'Motivo do cancelamento' })}>Cancelar</button>}</td></tr>)}</tbody></table>
      {lista.lista.length === 0 && <div className="vazio">Nenhuma avaliação.</div>}</div>
    {form && <Modal largo titulo={form.id ? 'Editar avaliação' : 'Nova avaliação'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h3>Identificação e operação</h3><div className="form">
        <label className="span1">Ciclo<input required value={form.ciclo} onChange={e => setForm({ ...form, ciclo: e.target.value })} /></label>
        <label className="span2">Funcionário<select required disabled={!!form.id} value={form.funcionario_id} onChange={e => setForm({ ...form, funcionario_id: e.target.value })}><option value="" />{opcoesFunc(funcs)}</select></label>
        <label className="span1">Gestor avaliador<input required value={form.gestor_avaliador} onChange={e => setForm({ ...form, gestor_avaliador: e.target.value })} /></label>
        <label className="span3">Metas<textarea required value={form.metas} onChange={e => setForm({ ...form, metas: e.target.value })} /></label>
        <label className="span1">Prazo das metas<input type="date" required value={form.prazo_metas} onChange={e => setForm({ ...form, prazo_metas: e.target.value })} /></label>
        <label className="span4">Feedback<textarea value={form.feedback} onChange={e => setForm({ ...form, feedback: e.target.value })} /></label>
        <label className="span4">Plano de desenvolvimento (obrigatório para nota abaixo de 7)<textarea value={form.plano_desenvolvimento} onChange={e => setForm({ ...form, plano_desenvolvimento: e.target.value })} /></label>
        <Grade titulo={`Competências — soma dos pesos ${num(soma, 0)} (deve ser 100) · nota final ${num(nota)}`} linhas={form.competencias} onChange={l => setForm({ ...form, competencias: l })}
          nova={() => ({ item: '', peso: '', nota: '', evidencia: '' })}
          colunas={[{ campo: 'item', rotulo: 'Competência' }, { campo: 'peso', rotulo: 'Peso', tipo: 'number', largura: 70 }, { campo: 'nota', rotulo: 'Nota (0–10)', tipo: 'number', largura: 70 }, { campo: 'evidencia', rotulo: 'Evidência' }]} />
      </div>{soma !== 100 && <div className="aviso">A soma dos pesos precisa ser 100.</div>}
      <div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Salvar</button></div></form>
    </Modal>}
  </>
}

// ---- portal do colaborador (ERP-0219) e atendimento do RH ----------------------------------------------

const TIPOS_SOL = ['FERIAS', 'ALTERACAO_CADASTRAL', 'DECLARACAO', 'ABONO_PONTO', 'DUVIDA_HOLERITE', 'OUTROS']

export function PortalColaborador() {
  const [me, setMe] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [holerite, setHolerite] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const carregar = useCallback(async () => { try { setMe(await api('/folha/portal/me')); setErro('') } catch (e: any) { setErro(e.message) } }, [])
  useEffect(() => { carregar() }, [carregar])
  const verHolerite = async (id: number) => { try { setHolerite(await api(`/folha/portal/holerites/${id}`)) } catch (e: any) { setErro(e.message) } }
  const solicitar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    const dados: any = {}
    if (form.tipo === 'FERIAS') { dados.inicio = form.inicio; dados.dias = Number(form.dias) }
    if (form.tipo === 'ALTERACAO_CADASTRAL') for (const k of ['banco', 'agencia', 'conta', 'telefone', 'email']) if (form[k]) dados[k] = form[k]
    if (form.tipo === 'ABONO_PONTO') dados.data = form.data
    try { await api('/folha/portal/solicitacoes', { body: { tipo: form.tipo, descricao: form.descricao, dados: Object.keys(dados).length ? dados : null } }); setForm(null); carregar() } catch (e: any) { setErro(e.message) }
  }
  const cancelar = async (s: any) => { if (await acaoEstado(`/folha/portal/solicitacoes/${s.id}/cancelar`, { confirmar: 'Cancelar a solicitação?' }, setErro)) carregar() }
  const ciencia = async (a: any) => { if (await acaoEstado(`/folha/portal/avaliacoes/${a.id}/ciencia`, { confirmar: 'Registrar ciência da avaliação?' }, setErro)) carregar() }
  if (!me) return <><div className="topo"><h1>Portal do colaborador</h1></div>
    {erro && (erro.includes('vinculado')  // claude-2: falta de vínculo não é erro do usuário; diz o que fazer
      ? <div className="card vazio orientacao">Seu usuário ainda não está ligado a um cadastro de funcionário, por isso não há holerites, férias ou ponto para mostrar. Peça ao RH para fazer o vínculo em <strong>Identidades e desligamento</strong>.</div>
      : <div className="erro">{erro}</div>)}</>
  const f = me.funcionario
  return <>
    <div className="topo"><h1>Olá, {f.nome.split(' ')[0]}</h1><button className="primario" onClick={() => { setErro(''); setForm({ tipo: 'FERIAS', descricao: '', inicio: hoje(30), dias: 30, data: hoje() }) }}>Nova solicitação</button></div>
    {erro && !form && <div className="erro">{erro}</div>}
    <div className="cards">
      <div className="card kpi"><div className="rotulo">Matrícula</div><div className="valor">{f.matricula}</div></div>
      <div className="card kpi"><div className="rotulo">Saldo de férias vencidas</div><div className="valor">{me.saldo_ferias.dias_vencidos} dias</div></div>
      <div className="card kpi"><div className="rotulo">Férias proporcionais</div><div className="valor">{num(me.saldo_ferias.dias_proporcionais, 1)} dias</div></div>
      <div className="card kpi"><div className="rotulo">Solicitações abertas</div><div className="valor">{me.solicitacoes_abertas}</div></div>
    </div>
    <p className="muted">{f.cargo} · {f.departamento} · admitido em {dataBR(f.admissao)} · Banco {f.banco ?? '—'} ag. {f.agencia ?? '—'} c/c {f.conta ?? '—'}</p>
    {me.comunicados.length > 0 && <div className="card"><h2>Comunicados</h2>{me.comunicados.map((c: any) => <div key={c.id}><strong>{c.titulo}</strong> <span className="muted">{dataBR(c.publicado_em)}</span><p>{c.texto}</p></div>)}</div>}
    <h2>Holerites disponíveis</h2>
    <div className="tabela"><table><thead><tr><th>Competência</th><th>Tipo</th><th className="num">Líquido</th><th /></tr></thead>
      <tbody>{me.holerites.map((h: any) => <tr key={h.id}><td>{MESES[h.mes - 1]}/{h.ano}</td><td>{rotulo(h.tipo)}</td><td className="num">{brl(h.liquido)}</td><td><button className="pequeno" onClick={() => verHolerite(h.id)}>Ver</button></td></tr>)}</tbody></table>
      {me.holerites.length === 0 && <div className="vazio">Nenhum recibo publicado.</div>}</div>
    <h2>Benefícios ativos</h2>
    <div className="tabela"><table><thead><tr><th>Benefício</th><th>Plano</th><th className="num">Sua parte</th></tr></thead>
      <tbody>{me.beneficios.map((b: any) => <tr key={b.id}><td>{rotulo(b.tipo)}</td><td>{b.operadora ? `${b.operadora} — ` : ''}{b.plano}</td><td className="num">{brl(b.valor_empregado)}</td></tr>)}</tbody></table>
      {me.beneficios.length === 0 && <div className="vazio">Nenhum benefício ativo.</div>}</div>
    {me.avaliacoes.length > 0 && <><h2>Avaliações de desempenho</h2>
      <div className="tabela"><table><thead><tr><th>Ciclo</th><th className="num">Nota</th><th>Classificação</th><th>Feedback</th><th /></tr></thead>
        <tbody>{me.avaliacoes.map((a: any) => <tr key={a.id}><td>{a.ciclo}</td><td className="num">{num(a.nota_final)}</td><td>{a.classificacao}</td><td>{a.feedback}</td>
          <td>{a.status === 'CONCLUIDA' ? <button className="pequeno primario" onClick={() => ciencia(a)}>Dar ciência</button> : <Status s={a.status} />}</td></tr>)}</tbody></table></div></>}
    <h2>Minhas solicitações</h2>
    <div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th>Descrição</th><th>Estado</th><th>Resposta</th><th /></tr></thead>
      <tbody>{me.solicitacoes.map((s: any) => <tr key={s.id}><td>{dataBR(s.data)}</td><td>{rotulo(s.tipo)}</td><td>{s.descricao}</td><td><Status s={s.estado} /></td><td>{s.resposta ?? ''}</td>
        <td>{s.estado === 'ABERTA' && <button className="pequeno perigo" onClick={() => cancelar(s)}>Cancelar</button>}</td></tr>)}</tbody></table>
      {me.solicitacoes.length === 0 && <div className="vazio">Nenhuma solicitação.</div>}</div>
    {holerite && <Modal titulo="Recibo de pagamento" onFechar={() => setHolerite(null)}><Holerite h={holerite} /><div className="botoes"><button onClick={() => setHolerite(null)}>Fechar</button></div></Modal>}
    {form && <Modal titulo="Nova solicitação" onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={solicitar}>
        <label className="span2">Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>{TIPOS_SOL.map(t => <option key={t} value={t}>{rotulo(t)}</option>)}</select></label>
        {form.tipo === 'FERIAS' && <><label className="span1">Início<input type="date" required value={form.inicio} onChange={e => setForm({ ...form, inicio: e.target.value })} /></label>
          <label className="span1">Dias<input type="number" min={5} max={30} required value={form.dias} onChange={e => setForm({ ...form, dias: e.target.value })} /></label></>}
        {form.tipo === 'ABONO_PONTO' && <label className="span2">Data<input type="date" required value={form.data} onChange={e => setForm({ ...form, data: e.target.value })} /></label>}
        {form.tipo === 'ALTERACAO_CADASTRAL' && ['banco', 'agencia', 'conta', 'telefone', 'email'].map(k => <label key={k} className="span1">{rotulo(k)}<input value={form[k] ?? ''} onChange={e => setForm({ ...form, [k]: e.target.value })} /></label>)}
        <label className="span4">Descrição<textarea required minLength={5} value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button className="primario">Enviar</button></div>
      </form></Modal>}
  </>
}

export function AtendimentoRH() {
  const { pode } = useAuth()
  const [aba, setAba] = useState<'solicitacoes' | 'comunicados' | 'integracao'>('solicitacoes')
  const [estado, setEstado] = useState('ABERTA')
  const sols = useLista(`/folha/solicitacoes${estado ? `?estado=${estado}` : ''}`)
  const coms = useLista('/folha/comunicados')
  const parceiros = useCadastro('/cadastros/parceiros')
  const naturezas = useCadastro('/cadastros/naturezas')
  const [integ, setInteg] = useState<any | null>(null)
  const [com, setCom] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  useEffect(() => {
    if (aba === 'integracao') api('/folha/integracao').then(i => setInteg(i ?? { parceiro_salarios_id: '', parceiro_inss_id: '', parceiro_fgts_id: '', parceiro_irrf_id: '', natureza_id: '', dia_vencimento_guias: 20, titulo_por_funcionario: true })).catch(e => setErro(e.message))
  }, [aba])
  const atender = async (s: any, aprovar: boolean) => {
    const resposta = await pedirTexto(aprovar ? 'Resposta ao colaborador' : 'Motivo da recusa')
    if (!resposta) return
    if (await acaoEstado(`/folha/solicitacoes/${s.id}/atender`, { body: { aprovar, resposta } }, setErro)) sols.carregar()
  }
  const salvarCom = async (e: React.FormEvent) => {
    e.preventDefault(); setErro('')
    try {
      await api(`/folha/comunicados${com.id ? `/${com.id}` : ''}`, { method: com.id ? 'PUT' : 'POST', body: { titulo: com.titulo, texto: com.texto, publicado_em: com.publicado_em, expira_em: com.expira_em || null, filial_id: com.filial_id || null } })
      setCom(null); coms.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const salvarInteg = async (e: React.FormEvent) => {
    e.preventDefault(); setErro(''); setOk('')
    const n = (v: any) => (v === '' || v === null ? null : Number(v))
    try {
      setInteg(await api('/folha/integracao', { method: 'PUT', body: { parceiro_salarios_id: n(integ.parceiro_salarios_id), parceiro_inss_id: n(integ.parceiro_inss_id), parceiro_fgts_id: n(integ.parceiro_fgts_id),
        parceiro_irrf_id: n(integ.parceiro_irrf_id), natureza_id: n(integ.natureza_id), dia_vencimento_guias: Number(integ.dia_vencimento_guias), titulo_por_funcionario: !!integ.titulo_por_funcionario } }))
      setOk('Integração salva.')
    } catch (e: any) { setErro(e.message) }
  }
  const fornecedores = parceiros.filter(p => p.eh_fornecedor)
  const selParceiro = (k: string, r: string) => <label className="span2">{r}<select required value={integ[k] ?? ''} onChange={e => setInteg({ ...integ, [k]: e.target.value })}><option value="" />{fornecedores.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
  return <>
    <div className="topo"><h1>Atendimento do RH</h1>{aba === 'comunicados' && pode('RH_ATENDIMENTO', 'incluir') && <button className="primario" onClick={() => { setErro(''); setCom({ titulo: '', texto: '', publicado_em: hoje(), expira_em: '', filial_id: '' }) }}>Novo comunicado</button>}</div>
    <div className="abas">{([['solicitacoes', 'Solicitações do portal'], ['comunicados', 'Comunicados'], ['integracao', 'Integração folha × financeiro']] as const).map(([k, r]) =>
      <button key={k} className={aba === k ? 'ativa' : ''} onClick={() => { setErro(''); setOk(''); setAba(k) }}>{r}</button>)}</div>
    {erro && !com && <div className="erro">{erro}</div>}
    {aba === 'solicitacoes' && <>
      <div className="filtros"><label>Estado<select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todos</option>{['ABERTA', 'ATENDIDA', 'RECUSADA', 'CANCELADA'].map(s => <option key={s} value={s}>{rotulo(s)}</option>)}</select></label></div>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Colaborador</th><th>Tipo</th><th>Descrição</th><th>Dados</th><th>Estado</th><th /></tr></thead>
        <tbody>{sols.lista.map(s => <tr key={s.id}><td>{dataBR(s.data)}</td><td>{s.matricula} — {s.funcionario}</td><td>{rotulo(s.tipo)}</td><td>{s.descricao}</td>
          <td>{s.dados ? Object.entries(s.dados).map(([k, v]) => `${k}: ${v}`).join(' · ') : ''}</td><td><Status s={s.estado} /></td>
          <td className="acoes">{s.estado === 'ABERTA' && pode('RH_ATENDIMENTO', 'atender') && <><button className="pequeno primario" onClick={() => atender(s, true)}>Atender</button><button className="pequeno perigo" onClick={() => atender(s, false)}>Recusar</button></>}</td></tr>)}</tbody></table>
        {sols.lista.length === 0 && <div className="vazio">Nenhuma solicitação.</div>}</div></>}
    {aba === 'comunicados' && <div className="tabela"><table><thead><tr><th>Título</th><th>Publicação</th><th>Expira</th><th /></tr></thead>
      <tbody>{coms.lista.map(c => <tr key={c.id}><td>{c.titulo}</td><td>{dataBR(c.publicado_em)}</td><td>{dataBR(c.expira_em)}</td>
        <td>{pode('RH_ATENDIMENTO', 'incluir') && <button className="pequeno" onClick={() => { setErro(''); setCom({ ...c, expira_em: c.expira_em ?? '', filial_id: c.filial_id ?? '' }) }}>Editar</button>}</td></tr>)}</tbody></table>
      {coms.lista.length === 0 && <div className="vazio">Nenhum comunicado.</div>}</div>}
    {aba === 'integracao' && integ && <form className="form card" onSubmit={salvarInteg}>
      <p className="span4 muted">Ao fechar a folha, o sistema gera os títulos a pagar: líquido (por funcionário com favorecido próprio ou agrupado) e as guias de INSS, FGTS e IRRF com vencimento no dia escolhido do mês seguinte (antecipado para dia útil).</p>
      {selParceiro('parceiro_salarios_id', 'Favorecido do líquido (agrupado)')}{selParceiro('parceiro_inss_id', 'INSS (GPS/DCTFWeb)')}
      {selParceiro('parceiro_fgts_id', 'FGTS (FGTS Digital)')}{selParceiro('parceiro_irrf_id', 'IRRF (DARF)')}
      <label className="span2">Natureza financeira<select value={integ.natureza_id ?? ''} onChange={e => setInteg({ ...integ, natureza_id: e.target.value })}><option value="" />{naturezas.filter(n => n.tipo === 'DESPESA').map(n => <option key={n.id} value={n.id}>{n.codigo} — {n.descricao}</option>)}</select></label>
      <label className="span1">Dia de vencimento das guias<input type="number" min={1} max={28} value={integ.dia_vencimento_guias} onChange={e => setInteg({ ...integ, dia_vencimento_guias: e.target.value })} /></label>
      <label className="check span4"><input type="checkbox" checked={!!integ.titulo_por_funcionario} onChange={e => setInteg({ ...integ, titulo_por_funcionario: e.target.checked })} /> Título por funcionário (quando ele tem cadastro de favorecido)</label>
      {ok && <div className="span4 muted">{ok}</div>}
      {pode('RH_INTEGRACAO', 'alterar') && <div className="span4 botoes"><button className="primario">Salvar integração</button></div>}
    </form>}
    {com && <Modal titulo={com.id ? 'Editar comunicado' : 'Novo comunicado'} onFechar={() => setCom(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form className="form" onSubmit={salvarCom}>
        <label className="span4">Título<input required value={com.titulo} onChange={e => setCom({ ...com, titulo: e.target.value })} /></label>
        <label className="span2">Publicação<input type="date" required value={com.publicado_em} onChange={e => setCom({ ...com, publicado_em: e.target.value })} /></label>
        <label className="span2">Expira em<input type="date" value={com.expira_em} onChange={e => setCom({ ...com, expira_em: e.target.value })} /></label>
        <label className="span4">Texto<textarea required value={com.texto} onChange={e => setCom({ ...com, texto: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setCom(null)}>Cancelar</button><button className="primario">Publicar</button></div>
      </form></Modal>}
  </>
}
