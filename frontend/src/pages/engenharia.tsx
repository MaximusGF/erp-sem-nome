import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, baixar, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { LinhaEtapas, ProximaAcao } from '../components/Fluxo'
import { Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'
import ChatContrato from './chat_contrato'
import { BriefingContrato, DesenvolvimentoContrato } from './engenharia_tecnico'

const E = '/engenharia'
export type Ref = {
  categorias_documento: Record<string, string>; categorias_reagendamento: Record<string, string>
  categorias_alteracao: Record<string, string>; tipos_desvio: Record<string, string>; etapas_desvio: string[]
  projetistas: { id: number; nome: string; email: string | null; ativo: boolean }[]
  eletros: { id: number; nome: string; ativo: boolean }[]; conferentes: { id: number; nome: string }[]
  consultores: { id: number; nome: string }[]; gerentes: { id: number; nome: string }[]
  configuracao: { dias_regulares: number[]; capacidade_medicao: number; capacidade_vistoria: number
    antecedencia_dias_uteis: number; documentos_visita: string[]; emails_habilitados: boolean }
  papel: string; usuario_id: number
}

export function useReferencias() {
  const [ref, setRef] = useState<Ref | null>(null)
  useEffect(() => { api<Ref>(`${E}/referencias`).then(setRef).catch(() => undefined) }, [])
  return ref
}

export const DIAS_SEMANA = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']
const SITUACOES_AMB: Record<string, string> = {
  CADASTRADO: 'Cadastrado', REVISAO_COMERCIAL: 'Revisão comercial', VISTORIA_APROVADA: 'Vistoria aprovada',
  NOVA_MEDICAO: 'Nova medição', APROVADO: 'Aprovado', PASSADO: 'Passado',
}
export const Amb = ({ s }: { s: string }) =>
  <span className={`status ${s === 'APROVADO' || s === 'PASSADO' ? 'CONCLUIDO' : s === 'REVISAO_COMERCIAL' ? 'CANCELADO'
    : s === 'NOVA_MEDICAO' ? 'PARCIAL' : 'ABERTO'}`}>{SITUACOES_AMB[s] ?? s}</span>

/** Data limite mínima (antecedência) e se o dia é regular, para orientar quem pede a visita. */
export function regularidade(ref: Ref | null, data: string) {
  if (!ref || !data) return ''
  const d = new Date(`${data}T12:00:00`)
  const wd = (d.getDay() + 6) % 7
  return ref.configuracao.dias_regulares.includes(wd) ? '' : `${DIAS_SEMANA[wd]} não é dia regular de visita: vai para a gerência.`
}

// ---- lista ------------------------------------------------------------------------------------------------------

export function ContratosEngenharia() {
  const [lista, setLista] = useState<any[]>([])
  const [q, setQ] = useState('')
  const [pasta, setPasta] = useState('')
  const [novo, setNovo] = useState(false)
  const [erro, setErro] = useState('')
  const navigate = useNavigate()
  const ref = useReferencias()

  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (q.trim()) qs.set('q', q.trim())
    if (pasta) qs.set('situacao_pasta', pasta)
    api<any[]>(`${E}/contratos?${qs}`).then(setLista).catch(e => setErro(e.message))
  }, [q, pasta])
  useEffect(() => { const t = setTimeout(carregar, 250); return () => clearTimeout(t) }, [carregar])

  return (
    <>
      <div className="topo">
        <h1>Contratos — Engenharia Bontempo</h1>
        {ref && ['MASTER', 'GERENTE', 'CONSULTOR'].includes(ref.papel) &&
          <button className="primario" onClick={() => setNovo(true)}>Novo contrato</button>}
      </div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label>Buscar<input value={q} placeholder="Cadastro, contrato ou cliente" onChange={e => setQ(e.target.value)} /></label>
        <label>Pasta<select value={pasta} onChange={e => setPasta(e.target.value)}>
          <option value="">Todas</option>{['NAO_INICIADA', 'PARCIAL', 'AGENDADA', 'REALIZADA'].map(p => <option key={p} value={p}>{rotuloCodigo(p)}</option>)}
        </select></label>
      </div>
      <div className="tabela"><table>
        <thead><tr><th>Cadastro</th><th>Contrato</th><th>Cliente</th><th>Consultor</th><th>Em obra</th>
          <th className="num">Ambientes</th><th className="num">Aprovados</th><th>Documentos</th><th>Etapas</th><th>Pasta</th></tr></thead>
        <tbody>{lista.map(c => (
          <tr key={c.id} className="clicavel" onClick={() => navigate(`${E}/contratos/${c.id}`)}>
            <td><Link to={`${E}/contratos/${c.id}`}>{c.numero_cadastro}</Link></td><td>{c.numero_contrato ?? '—'}</td>
            <td>{c.cliente}</td><td>{c.consultor}</td><td>{c.em_obra ? 'Sim' : 'Não'}</td>
            <td className="num">{c.ambientes}{c.contratados != null && c.contratados !== c.ambientes ? ` / ${c.contratados}` : ''}</td>
            <td className="num">{c.aprovados}</td>
            <td>{c.documentacao_completa ? <span className="status CONCLUIDO">Completa</span>
              : c.pronto_para_visita ? <span className="status PARCIAL">Pronta p/ visita</span> : <span className="status ABERTO">Pendente</span>}</td>
            <td>{c.liberacao_etapas ? rotuloCodigo(c.liberacao_etapas) : '—'}</td><td><Situacao s={c.situacao_pasta} /></td>
          </tr>))}</tbody>
      </table>
      {lista.length === 0 && <div className="vazio">Nenhum contrato encontrado.</div>}</div>
      {novo && ref && <FormContrato ref_={ref} fechar={() => setNovo(false)}
        salvo={c => { setNovo(false); navigate(`${E}/contratos/${c.id}`) }} />}
    </>
  )
}

function FormContrato({ ref_, contrato, fechar, salvo }: { ref_: Ref; contrato?: any; fechar: () => void; salvo: (c: any) => void }) {
  const [clientes, setClientes] = useState<any[]>([])
  const [f, setF] = useState<any>(contrato ? { ...contrato } : {
    cliente_id: null, numero_contrato: '', tipo_venda: 'NORMAL', quantidade_ambientes: null, projetista_id: null,
    especificador: '', em_obra: null, endereco_montagem: '', responsavel_obra: '', contato_obra: '', reaproveitamento: '',
    fechamento_outras_lojas: '', espessura_bancada: '', observacao: '', consultor_id: null })
  const [novoProjetista, setNovoProjetista] = useState('')
  const [projetistas, setProjetistas] = useState(ref_.projetistas)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>('/cadastros/parceiros?eh_cliente=true').then(setClientes).catch(() => undefined) }, [])
  const gerente = ['MASTER', 'GERENTE'].includes(ref_.papel)
  const campo = (k: string) => ({ value: f[k] ?? '', onChange: (e: any) => setF({ ...f, [k]: e.target.value }) })

  const salvar = async () => {
    try {
      setErro('')
      const corpo = { ...f, quantidade_ambientes: f.quantidade_ambientes === '' || f.quantidade_ambientes == null ? null : Number(f.quantidade_ambientes),
        em_obra: f.em_obra === '' ? null : f.em_obra, projetista_id: f.projetista_id || null, consultor_id: f.consultor_id || null }
      const c = contrato ? await api(`${E}/contratos/${contrato.id}`, { method: 'PUT', body: { ...corpo, versao: contrato.versao } })
        : await api(`${E}/contratos`, { body: corpo })
      salvo(c)
    } catch (e: any) { setErro(e.message) }
  }
  const criarProjetista = async () => {
    try { const p = await api(`${E}/projetistas`, { body: { nome: novoProjetista } }); setProjetistas([...projetistas, p]); setF({ ...f, projetista_id: p.id }); setNovoProjetista('') }
    catch (e: any) { setErro(e.message) }
  }

  return (
    <Modal titulo={contrato ? `Editar ${contrato.numero_cadastro}` : 'Novo contrato'} onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <div className="grupo span4">Identificação</div>
        <label className="span2">Cliente *<select value={f.cliente_id ?? ''} onChange={e => setF({ ...f, cliente_id: Number(e.target.value) || null })}>
          <option value="">Selecione…</option>{clientes.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
        <label className="span1">Nº do contrato<input {...campo('numero_contrato')} /></label>
        <label className="span1">Tipo de venda<select {...campo('tipo_venda')}><option value="NORMAL">Normal</option><option value="FUTURA">Futura</option></select></label>
        <label className="span1">Ambientes contratados<input type="number" min={0} max={200} {...campo('quantidade_ambientes')} /></label>
        <div className="grupo span4">Responsáveis</div>
        {gerente && <label className="span1">Consultor<select value={f.consultor_id ?? ''} onChange={e => setF({ ...f, consultor_id: Number(e.target.value) || null })}>
          <option value="">Eu mesmo</option>{ref_.consultores.map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>}
        <label className="span1">Projetista<select value={f.projetista_id ?? ''} onChange={e => setF({ ...f, projetista_id: Number(e.target.value) || null })}>
          <option value="">—</option>{projetistas.filter(p => p.ativo).map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label className="span1">Novo projetista<input value={novoProjetista} onChange={e => setNovoProjetista(e.target.value)} placeholder="Nome" /></label>
        <div className="span1" style={{ alignSelf: 'end' }}><button disabled={novoProjetista.trim().length < 3} onClick={criarProjetista}>Cadastrar projetista</button></div>
        <label className="span2">Especificador<input {...campo('especificador')} /></label>
        <div className="grupo span4">Obra</div>
        <label className="span1">Em obra? *<select value={f.em_obra == null ? '' : f.em_obra ? 'S' : 'N'}
          onChange={e => setF({ ...f, em_obra: e.target.value === '' ? null : e.target.value === 'S' })}>
          <option value="">Selecione…</option><option value="S">Sim</option><option value="N">Não</option></select></label>
        <label className="span3">Endereço de montagem<input {...campo('endereco_montagem')} /></label>
        <label className="span2">Responsável pela obra<input {...campo('responsavel_obra')} /></label>
        <label className="span2">Contato<input {...campo('contato_obra')} /></label>
        <div className="grupo span4">Comercial complementar</div>
        <label className="span2">Reaproveitamento<input {...campo('reaproveitamento')} /></label>
        <label className="span2">Fechamento com outras lojas<input {...campo('fechamento_outras_lojas')} /></label>
        <label className="span2">Espessura da bancada (sem detalhamento)<input {...campo('espessura_bancada')} placeholder="ex.: 20 mm" /></label>
        <label className="span4">Observação<textarea rows={2} {...campo('observacao')} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
    </Modal>
  )
}

// ---- detalhe -------------------------------------------------------------------------------------------------------

const ABAS = ['Resumo', 'Documentos', 'Ambientes', 'Visitas', 'Pasta', 'Briefing', 'Desenvolvimento técnico', 'Alterações', 'Desvios', 'Conversa', 'Histórico'] as const

export function ContratoEngenharia() {
  const { id } = useParams()
  const [c, setC] = useState<any>(null)
  const [aba, setAba] = useState<(typeof ABAS)[number]>('Resumo')
  const [editando, setEditando] = useState(false)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const ref = useReferencias()

  const carregar = useCallback(() => {
    api(`${E}/contratos/${id}`).then(setC).catch(e => setErro(e.message))
  }, [id])
  useEffect(() => { carregar() }, [carregar])

  /** Executa um comando que devolve o contrato atualizado. */
  const acao = async (rota: string, opts: { method?: string; body?: unknown; form?: FormData }, msg: string) => {
    try { setErro(''); setOk(''); const r = await api(rota, opts); if (r?.ambientes_detalhe) setC(r); else carregar(); setOk(msg); return true }
    catch (e: any) { setErro(e.message); return false }
  }

  if (!c) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const p = c.permissoes
  const etapas = [{ nome: 'Cadastro', estados: ['CAD'] }, { nome: 'Documentos e ambientes', estados: ['DOC'] },
    { nome: 'Visitas', estados: ['VIS'] }, { nome: 'Etapas liberadas', estados: ['LIB'] }, { nome: 'Passagem de pasta', estados: ['PAS'] }]
  const marco = c.situacao_pasta === 'REALIZADA' ? 'PAS' : c.liberacao_etapas ? 'LIB'
    : c.solicitacoes.length ? 'VIS' : c.ambientes ? 'DOC' : 'CAD'
  const bloqueios: string[] = []
  if (!c.completude.pronto_medicao) bloqueios.push(`Documentos para pedir visita: ${c.completude.faltam_para_visita.join(', ')}`)
  if (c.em_revisao) bloqueios.push(`${c.em_revisao} ambiente(s) em revisão comercial`)
  if (c.nao_aptos) bloqueios.push(`${c.nao_aptos} ambiente(s) não apto(s) (checklist com "Não")`)
  const proxima = c.situacao_pasta === 'REALIZADA' ? 'Pasta passada. Mudanças seguem como alterações de projeto.'
    : c.todos_aprovados ? 'Todos os ambientes aprovados: agende a passagem de pasta.'
      : c.aprovados ? 'Parte aprovada: peça nova visita dos pendentes ou a liberação antecipada.'
        : 'Cadastre os ambientes e a documentação e solicite a vistoria ou a medição.'

  return (
    <>
      <div className="topo">
        <h1>{c.numero_cadastro} — {c.cliente}</h1>
        <div className="botoes">
          <Link className="botao" to={`${E}/contratos/${c.id}/relatorio`}>Relatório A4</Link>
          {p.editar && <button onClick={() => setEditando(true)}>Editar cadastro</button>}
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <LinhaEtapas titulo="Etapas do contrato" etapas={etapas} estado={marco} />
      <ProximaAcao texto={proxima} bloqueios={bloqueios} />
      <div className="abas">{ABAS.map(a => <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>{a}</button>)}</div>

      {aba === 'Resumo' && <Resumo c={c} />}
      {aba === 'Documentos' && ref && <Documentos c={c} ref_={ref} acao={acao} />}
      {aba === 'Ambientes' && ref && <Ambientes c={c} ref_={ref} acao={acao} />}
      {aba === 'Visitas' && ref && <Visitas c={c} ref_={ref} acao={acao} />}
      {aba === 'Pasta' && <Pasta c={c} acao={acao} />}
      {aba === 'Briefing' && <BriefingContrato contratoId={c.id} />}
      {aba === 'Desenvolvimento técnico' && <DesenvolvimentoContrato contratoId={c.id} ambientes={c.ambientes_detalhe} />}
      {aba === 'Alterações' && ref && <Alteracoes c={c} ref_={ref} acao={acao} />}
      {aba === 'Desvios' && ref && <DesviosContrato c={c} ref_={ref} acao={acao} carregar={carregar} />}
      {aba === 'Conversa' && <ChatContrato contratoId={c.id} titulo={`${c.numero_cadastro} — ${c.cliente}`} />}
      {aba === 'Histórico' && <Historico id={c.id} />}
      {editando && ref && <FormContrato ref_={ref} contrato={c} fechar={() => setEditando(false)}
        salvo={n => { setC(n); setEditando(false); setOk('Cadastro salvo') }} />}
    </>
  )
}

function Resumo({ c }: { c: any }) {
  const linha = (r: string, v: any) => <div><div className="rotulo">{r}</div><div>{v || '—'}</div></div>
  return (
    <>
      <div className="cards">
        <div className="card kpi"><div className="rotulo">Ambientes</div><div className="valor">{c.ambientes}{c.contratados != null ? ` / ${c.contratados}` : ''}</div></div>
        <div className="card kpi"><div className="rotulo">Aprovados</div><div className="valor">{c.aprovados}</div></div>
        <div className="card kpi"><div className="rotulo">Passados</div><div className="valor">{c.passados}</div></div>
        <div className="card kpi alerta"><div className="rotulo">Em revisão</div><div className="valor">{c.em_revisao}</div></div>
        <div className="card kpi"><div className="rotulo">Documentação</div><div className="valor">{c.completude.completo ? 'Completa' : `${7 - c.completude.faltam.length}/7`}</div></div>
      </div>
      <div className="card"><div className="grade-dados">
        {linha('Nº do contrato', c.numero_contrato)}{linha('Tipo de venda', rotuloCodigo(c.tipo_venda))}
        {linha('Consultor', c.consultor)}{linha('Projetista', c.projetista)}{linha('Especificador', c.especificador)}
        {linha('Em obra', c.em_obra ? 'Sim' : 'Não')}{linha('Endereço de montagem', c.endereco_montagem)}
        {linha('Responsável pela obra', c.responsavel_obra)}{linha('Contato', c.contato_obra)}
        {linha('Reaproveitamento', c.reaproveitamento)}{linha('Fechamento com outras lojas', c.fechamento_outras_lojas)}
        {linha('Espessura da bancada', c.espessura_bancada)}{linha('Liberação das etapas', c.liberacao_etapas && rotuloCodigo(c.liberacao_etapas))}
        {linha('Pasta', rotuloCodigo(c.situacao_pasta))}{linha('Observação', c.observacao)}
      </div></div>
    </>
  )
}

function Documentos({ c, ref_, acao }: { c: any; ref_: Ref; acao: any }) {
  const [validando, setValidando] = useState<any>(null)
  const [obs, setObs] = useState('')
  const enviar = (categoria: string, arquivo: File | undefined) => {
    if (!arquivo) return
    const form = new FormData(); form.append('categoria', categoria); form.append('arquivo', arquivo)
    acao(`${E}/contratos/${c.id}/documentos`, { form }, `${arquivo.name} anexado`)
  }
  const exigidos = ref_.configuracao.documentos_visita
  return (
    <>
      <p className="muted">Presença do arquivo libera a visita; a validação do conteúdo é registrada à parte por quem confere.
        {c.espessura_bancada && ' A espessura informada da bancada substitui o detalhamento.'}</p>
      <div className="tabela"><table>
        <thead><tr><th>Categoria</th><th>Exigido para visita</th><th>Arquivos</th><th></th></tr></thead>
        <tbody>{Object.entries(ref_.categorias_documento).map(([cat, nome]) => {
          const docs = c.documentos.filter((d: any) => d.categoria === cat)
          return (
            <tr key={cat}>
              <td>{nome}{c.completude.presentes.includes(cat) ? ' ✓' : ''}</td>
              <td>{exigidos.includes(cat) ? 'Sim' : 'Não'}</td>
              <td style={{ whiteSpace: 'normal' }}>{docs.length === 0 ? <span className="muted">—</span> : docs.map((d: any) => (
                <div key={d.id} className="linha-doc">
                  <button className="link" onClick={() => baixar(`${E}/documentos/${d.id}/arquivo`, { nome: d.nome })}>{d.nome}</button>
                  {' '}<Situacao s={d.validacao} /> <small className="muted">{dataBR(d.enviado_em)}</small>
                  {d.observacao_validacao && <small className="muted"> — {d.observacao_validacao}</small>}
                  {c.permissoes.validar_documentos && d.validacao === 'PENDENTE' &&
                    <button className="pequeno" onClick={() => { setValidando(d); setObs('') }}>Validar</button>}
                  {c.permissoes.anexar && d.validacao !== 'VALIDADO' &&
                    <button className="pequeno perigo" onClick={() => acao(`${E}/documentos/${d.id}`, { method: 'DELETE' }, 'Documento excluído')}>Excluir</button>}
                </div>))}</td>
              <td className="acoes">{c.permissoes.anexar && docs.length < 5 && (
                <label className="botao pequeno">Anexar<input type="file" hidden accept=".pdf,.jpg,.jpeg,.png,.webp,.heic,.dwg,.dxf"
                  onChange={e => { enviar(cat, e.target.files?.[0]); e.target.value = '' }} /></label>)}</td>
            </tr>)
        })}</tbody>
      </table></div>
      {validando && (
        <Modal titulo={`Validar ${validando.nome}`} onFechar={() => setValidando(null)} estreito>
          <div className="form"><label className="span4">Observação (obrigatória para rejeitar)<textarea rows={2} value={obs} onChange={e => setObs(e.target.value)} /></label></div>
          <div className="botoes">
            <button className="perigo" onClick={async () => { if (await acao(`${E}/documentos/${validando.id}/validar`, { body: { aprovado: false, observacao: obs } }, 'Documento rejeitado')) setValidando(null) }}>Rejeitar</button>
            <button className="primario" onClick={async () => { if (await acao(`${E}/documentos/${validando.id}/validar`, { body: { aprovado: true, observacao: obs || null } }, 'Documento validado')) setValidando(null) }}>Validar</button>
          </div>
        </Modal>
      )}
    </>
  )
}

function Ambientes({ c, ref_, acao }: { c: any; ref_: Ref; acao: any }) {
  const [lista, setLista] = useState<any[]>(c.ambientes_detalhe.map((a: any) => ({ ...a })))
  const [aberto, setAberto] = useState<number | null>(null)
  const [revisao, setRevisao] = useState<any>(null)
  const [reabrir, setReabrir] = useState<any>(null)
  const [texto, setTexto] = useState('')
  const [tipo, setTipo] = useState('MEDICAO')
  useEffect(() => { setLista(c.ambientes_detalhe.map((a: any) => ({ ...a }))) }, [c])
  const protegido = (a: any) => a.passado_em || a.solicitacao_ativa_id || a.medicao_aprovada_em || a.vistoria_aprovada_em
  const muda = (i: number, k: string, v: any) => setLista(lista.map((a, j) => j === i ? { ...a, [k]: v } : a))
  const resposta = (a: any, item: number) => a.respostas.find((r: any) => r.item_id === item)
  const responder = (i: number, item: number, k: string, v: any) => {
    const a = lista[i]
    const outras = a.respostas.filter((r: any) => r.item_id !== item)
    const atual = resposta(a, item) ?? { item_id: item, resposta: null, observacao: null }
    muda(i, 'respostas', [...outras, { ...atual, [k]: v || null }])
  }
  const salvar = () => acao(`${E}/contratos/${c.id}/ambientes`, { method: 'PUT', body: {
    versao: c.versao, ambientes: lista.map(a => ({ id: a.id, nome: a.nome, valor: a.valor === '' ? null : a.valor, previsao: a.previsao || null,
      observacao: a.observacao || null, reaproveitamento: a.reaproveitamento || null, respostas: a.respostas, eletros: a.eletros })) } },
  'Ambientes salvos')
  const editavel = c.permissoes.editar && c.situacao_pasta !== 'REALIZADA'

  return (
    <>
      <p className="muted">Checklist {c.em_obra ? 'de contrato em obra' : 'de contrato sem obra'}. "Não" registra impedimento e deixa
        o ambiente não apto; em branco não impede. Ambiente com visita ativa ou aprovado só aceita valor, previsão e observação.</p>
      <div className="tabela"><table>
        <thead><tr><th>#</th><th>Ambiente</th><th className="num">Valor (R$)</th><th>Previsão</th><th>Aptidão</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map((a, i) => (
          <tr key={a.id ?? `n${i}`}>
            <td>{i + 1}</td>
            <td><input value={a.nome} disabled={!editavel || !!protegido(a)} onChange={e => muda(i, 'nome', e.target.value)} /></td>
            <td className="num"><input type="number" style={{ width: 110 }} value={a.valor ?? ''} disabled={!editavel} onChange={e => muda(i, 'valor', e.target.value)} /></td>
            <td><input type="date" value={a.previsao ?? ''} disabled={!editavel} onChange={e => muda(i, 'previsao', e.target.value)} /></td>
            <td>{a.id ? (a.apto ? <span className="status CONCLUIDO">Apto</span> : <span className="status CANCELADO" title={(a.impedimentos ?? []).join('\n')}>Não apto</span>) : '—'}</td>
            <td>{a.id ? <Amb s={a.situacao} /> : 'Novo'}{a.precisa_revisao && <div className="muted" style={{ whiteSpace: 'normal' }}>{a.motivo_revisao}</div>}</td>
            <td className="acoes">
              <button className="pequeno" onClick={() => setAberto(aberto === i ? null : i)}>{aberto === i ? 'Fechar' : 'Checklist e eletros'}</button>
              {a.precisa_revisao && editavel && <button className="pequeno primario" onClick={() => { setRevisao(a); setTexto('') }}>Registrar revisão</button>}
              {c.permissoes.reabrir && (a.medicao_aprovada_em || a.vistoria_aprovada_em) && !a.passado_em && !a.solicitacao_ativa_id &&
                <button className="pequeno" onClick={() => { setReabrir(a); setTexto(''); setTipo('MEDICAO') }}>Reabrir</button>}
              {editavel && !a.id && <button className="pequeno perigo" onClick={() => setLista(lista.filter((_, j) => j !== i))}>Remover</button>}
            </td>
          </tr>))}</tbody>
      </table></div>
      {aberto != null && lista[aberto] && (
        <div className="card" style={{ marginTop: 12 }}>
          <strong>{lista[aberto].nome} — checklist comercial</strong>
          <div className="tabela"><table>
            <thead><tr><th>Requisito</th><th>Resposta</th><th>Observação</th></tr></thead>
            <tbody>{c.checklist.map((it: any) => {
              const r = resposta(lista[aberto], it.id)
              const bloq = !editavel || !!protegido(lista[aberto])
              return (
                <tr key={it.id}><td style={{ whiteSpace: 'normal' }}>{it.descricao}</td>
                  <td><select disabled={bloq} value={r?.resposta ?? ''} onChange={e => responder(aberto, it.id, 'resposta', e.target.value)}>
                    <option value="">Em branco</option><option value="SIM">Sim</option><option value="NAO">Não</option></select></td>
                  <td><input disabled={bloq} value={r?.observacao ?? ''} onChange={e => responder(aberto, it.id, 'observacao', e.target.value)} /></td></tr>)
            })}</tbody>
          </table></div>
          <div className="form" style={{ marginTop: 8 }}>
            <label className="span2">Reaproveitamento (móveis, eletros, bancadas)<input disabled={!editavel} value={lista[aberto].reaproveitamento ?? ''} onChange={e => muda(aberto, 'reaproveitamento', e.target.value)} /></label>
            <label className="span2">Observação<input disabled={!editavel} value={lista[aberto].observacao ?? ''} onChange={e => muda(aberto, 'observacao', e.target.value)} /></label>
          </div>
          <strong style={{ display: 'block', marginTop: 8 }}>Eletrodomésticos</strong>
          {lista[aberto].eletros.map((el: any, k: number) => (
            <div key={k} className="filtros">
              <select disabled={!editavel || !!protegido(lista[aberto])} value={el.tipo_eletro_id} onChange={e => muda(aberto, 'eletros', lista[aberto].eletros.map((x: any, j: number) => j === k ? { ...x, tipo_eletro_id: Number(e.target.value) } : x))}>
                {ref_.eletros.filter(t => t.ativo).map(t => <option key={t.id} value={t.id}>{t.nome}</option>)}</select>
              <input placeholder="Modelo" disabled={!editavel || !!protegido(lista[aberto])} value={el.modelo ?? ''} onChange={e => muda(aberto, 'eletros', lista[aberto].eletros.map((x: any, j: number) => j === k ? { ...x, modelo: e.target.value } : x))} />
              {editavel && !protegido(lista[aberto]) && <button className="pequeno perigo" onClick={() => muda(aberto, 'eletros', lista[aberto].eletros.filter((_: any, j: number) => j !== k))}>Remover</button>}
            </div>))}
          {editavel && !protegido(lista[aberto]) && ref_.eletros.length > 0 &&
            <button className="pequeno" onClick={() => muda(aberto, 'eletros', [...lista[aberto].eletros, { tipo_eletro_id: ref_.eletros[0].id, modelo: '' }])}>Adicionar eletrodoméstico</button>}
          {lista[aberto].reaberturas?.length > 0 && <p className="muted">Reaberturas: {lista[aberto].reaberturas.map((r: any) => `${dataBR(r.em)} ${rotuloCodigo(r.tipo)} — ${r.motivo}`).join(' · ')}</p>}
        </div>
      )}
      {editavel && <div className="botoes">
        <button onClick={() => setLista([...lista, { id: null, nome: '', valor: '', previsao: '', respostas: [], eletros: [], apto: true }])}>Adicionar ambiente</button>
        <button className="primario" onClick={salvar}>Salvar ambientes</button></div>}
      {revisao && (
        <Modal titulo={`Revisão comercial — ${revisao.nome}`} onFechar={() => setRevisao(null)} estreito>
          <p className="muted">{revisao.motivo_revisao}</p>
          <div className="form"><label className="span4">O que foi revisado (mínimo 10 caracteres)<textarea rows={3} value={texto} onChange={e => setTexto(e.target.value)} /></label></div>
          <div className="botoes"><button className="primario" disabled={texto.trim().length < 10} onClick={async () => {
            if (await acao(`${E}/contratos/${c.id}/ambientes/${revisao.id}/revisao`, { body: { descricao: texto } }, 'Revisão registrada')) setRevisao(null) }}>Registrar</button></div>
        </Modal>
      )}
      {reabrir && (
        <Modal titulo={`Reabrir ${reabrir.nome}`} onFechar={() => setReabrir(null)} estreito>
          <p className="muted">A aprovação anterior fica guardada no histórico.</p>
          <div className="form">
            <label className="span4">Refazer<select value={tipo} onChange={e => setTipo(e.target.value)}>
              <option value="MEDICAO">Só a medição</option><option value="VISTORIA_E_MEDICAO">Vistoria e medição</option></select></label>
            <label className="span4">Justificativa (mínimo 10 caracteres)<textarea rows={3} value={texto} onChange={e => setTexto(e.target.value)} /></label>
          </div>
          <div className="botoes"><button className="primario" disabled={texto.trim().length < 10} onClick={async () => {
            if (await acao(`${E}/contratos/${c.id}/ambientes/${reabrir.id}/reabrir`, { body: { tipo, motivo: texto } }, 'Ambiente reaberto')) setReabrir(null) }}>Reabrir</button></div>
        </Modal>
      )}
    </>
  )
}

function Visitas({ c, ref_, acao }: { c: any; ref_: Ref; acao: any }) {
  const [novo, setNovo] = useState<any>(null)
  const [cancelando, setCancelando] = useState<any>(null)
  const [motivo, setMotivo] = useState('')
  const elegivel = (a: any, etapa: string) => {
    if (a.situacao === 'APROVADO' || a.situacao === 'PASSADO') return 'já aprovado'
    if (etapa === 'VISTORIA' && a.situacao === 'VISTORIA_APROVADA') return 'vistoria já aprovada'
    if (a.solicitacao_ativa_id) return 'em outra solicitação'
    if (a.precisa_revisao) return 'revisão comercial pendente'
    if (!a.apto) return 'não apto'
    return ''
  }
  const abrir = (origem?: any) => {
    const etapa = origem?.etapa ?? 'MEDICAO'
    const ids = origem ? origem.pendentes_reagendaveis.map((a: any) => a.id)
      : c.ambientes_detalhe.filter((a: any) => !elegivel(a, etapa)).map((a: any) => a.id)
    setNovo({ etapa, ambiente_ids: ids, data_desejada: hoje(7), hora_desejada: '09:00', justificativa: '', desvio_id: null,
      origem_id: origem?.id ?? null, observacao: '' })
  }
  // claude-2 — V10 pacote B2 (AUT-032): janelas livres (dias regulares com vaga) para escolher com um toque
  const [janelas, setJanelas] = useState<any[]>([])
  const etapaNovo = novo?.etapa
  useEffect(() => {
    if (!etapaNovo) { setJanelas([]); return }
    api<any>(`${E}/contratos/${c.id}/janelas?etapa=${etapaNovo}&dias=21`).then(r => setJanelas(r.janelas ?? [])).catch(() => setJanelas([]))
  }, [etapaNovo, c.id])
  const desviosAbertos = c.desvios.filter((d: any) => d.estado === 'ABERTO' && !['LIBERACAO_ANTECIPADA', 'PASSAGEM_PARCIAL'].includes(d.tipo))

  return (
    <>
      {c.permissoes.solicitar && c.situacao_pasta !== 'REALIZADA' && <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <button className="primario" onClick={() => abrir()}>Solicitar vistoria ou medição</button></div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Etapa</th><th>Tipo</th><th>Desejada</th><th>Confirmada</th><th>Conferente</th><th>Estado</th><th>Ambientes</th><th></th></tr></thead>
        <tbody>{c.solicitacoes.map((s: any) => (
          <tr key={s.id}>
            <td><Link to={`${E}/visitas/${s.id}`}>{s.numero}</Link></td>
            <td>{rotuloCodigo(s.etapa)}{s.etapa !== s.etapa_solicitada && <small className="muted"> (pedida {rotuloCodigo(s.etapa_solicitada).toLowerCase()})</small>}</td>
            <td>{rotuloCodigo(s.tipo)}{s.excecoes.length > 0 && <small className="muted"> — {s.excecoes.join(', ')}</small>}</td>
            <td>{dataBR(s.data_desejada)} {s.hora_desejada}</td>
            <td>{s.data_confirmada ? `${dataBR(s.data_confirmada)} ${s.hora_confirmada}` : '—'}</td>
            <td>{s.conferente ?? '—'}</td><td><Situacao s={s.estado} /></td>
            <td style={{ whiteSpace: 'normal' }}>{s.ambientes.map((a: any) => `${a.nome}${a.resultado ? ` (${rotuloCodigo(a.resultado).toLowerCase()})` : ''}`).join(', ')}</td>
            <td className="acoes">
              {c.permissoes.solicitar && ['AGUARDANDO_GERENTE', 'AGUARDANDO_LIDER', 'CONFIRMADA', 'REAGENDADA'].includes(s.estado) &&
                <button className="pequeno perigo" onClick={() => { setCancelando(s); setMotivo('') }}>Cancelar</button>}
              {c.permissoes.solicitar && s.estado === 'CONCLUIDA' && <PendentesBotao s={s} abrir={abrir} />}
            </td>
          </tr>))}</tbody>
      </table>{c.solicitacoes.length === 0 && <div className="vazio">Nenhuma visita solicitada.</div>}</div>

      {novo && (
        <Modal titulo={novo.origem_id ? 'Nova visita dos pendentes' : 'Solicitar visita'} onFechar={() => setNovo(null)} largo>
          <div className="form">
            <label className="span2">Etapa<select value={novo.etapa} disabled={!!novo.origem_id} onChange={e => setNovo({ ...novo, etapa: e.target.value })}>
              <option value="VISTORIA">Vistoria (opcional)</option><option value="MEDICAO">Medição (checklist integrado)</option></select></label>
            <label className="span1">Data desejada<input type="date" min={hoje()} value={novo.data_desejada} onChange={e => setNovo({ ...novo, data_desejada: e.target.value })} /></label>
            <label className="span1">Horário<input type="time" value={novo.hora_desejada} onChange={e => setNovo({ ...novo, hora_desejada: e.target.value })} /></label>
          </div>
          {janelas.length > 0 && <><strong>Janelas livres</strong>
            <div className="chips">{janelas.slice(0, 6).flatMap((j: any) => j.vagas.slice(0, 2).map((v: any) =>
              <button type="button" key={`${j.data}${v.hora}${v.conferente_id}`} className="pequeno"
                onClick={() => setNovo({ ...novo, data_desejada: j.data, hora_desejada: v.hora })}>{dataBR(j.data)} {v.hora} · {v.conferente}</button>))}</div></>}
          <p className="muted">Dias regulares: {ref_.configuracao.dias_regulares.map(d => DIAS_SEMANA[d]).join(', ')} · antecedência mínima de {ref_.configuracao.antecedencia_dias_uteis} dias úteis.
            {' '}{regularidade(ref_, novo.data_desejada)}</p>
          <strong>Ambientes</strong>
          <div className="chips">{c.ambientes_detalhe.map((a: any) => {
            const motivo_ = elegivel(a, novo.etapa)
            const marcado = novo.ambiente_ids.includes(a.id)
            return <button key={a.id} disabled={!!motivo_} title={motivo_} className={`chip${marcado ? ' on' : ''}`}
              onClick={() => setNovo({ ...novo, ambiente_ids: marcado ? novo.ambiente_ids.filter((x: number) => x !== a.id) : [...novo.ambiente_ids, a.id] })}>
              {a.nome}{motivo_ ? ` (${motivo_})` : ''}</button>
          })}</div>
          <div className="form" style={{ marginTop: 12 }}>
            {desviosAbertos.length > 0 && <label className="span2">Autorização prévia (desvio)<select value={novo.desvio_id ?? ''} onChange={e => setNovo({ ...novo, desvio_id: Number(e.target.value) || null })}>
              <option value="">Nenhuma</option>{desviosAbertos.map((d: any) => <option key={d.id} value={d.id}>{d.numero} — {d.tipo_nome}</option>)}</select></label>}
            <label className="span4">Justificativa da exceção (parcial, fora do calendário ou antecedência curta — mínimo 10 caracteres)
              <textarea rows={2} value={novo.justificativa} onChange={e => setNovo({ ...novo, justificativa: e.target.value })} /></label>
            <label className="span4">Observação<input value={novo.observacao} onChange={e => setNovo({ ...novo, observacao: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={async () => {
            if (await acao(`${E}/contratos/${c.id}/solicitacoes`, { body: { ...novo, justificativa: novo.justificativa || null, observacao: novo.observacao || null } }, 'Visita solicitada')) setNovo(null) }}>Solicitar</button></div>
        </Modal>
      )}
      {cancelando && (
        <Modal titulo={`Cancelar ${cancelando.numero}`} onFechar={() => setCancelando(null)} estreito>
          <div className="form"><label className="span4">Justificativa (mínimo 10 caracteres)<textarea rows={2} value={motivo} onChange={e => setMotivo(e.target.value)} /></label></div>
          <div className="botoes"><button className="perigo" disabled={motivo.trim().length < 10} onClick={async () => {
            if (await acao(`${E}/solicitacoes/${cancelando.id}/cancelar`, { body: { motivo, versao: cancelando.versao } }, 'Visita cancelada')) setCancelando(null) }}>Cancelar visita</button></div>
        </Modal>
      )}
    </>
  )
}

function PendentesBotao({ s, abrir }: { s: any; abrir: (o: any) => void }) {
  const [det, setDet] = useState<any>(null)
  useEffect(() => { api(`${E}/solicitacoes/${s.id}`).then(setDet).catch(() => undefined) }, [s.id])
  if (!det || det.pendentes_reagendaveis.length === 0) return null
  return <button className="pequeno primario" onClick={() => abrir(det)}>Reagendar pendentes ({det.pendentes_reagendaveis.length})</button>
}

function Pasta({ c, acao }: { c: any; acao: any }) {
  const [justificativa, setJustificativa] = useState('')
  const [integral, setIntegral] = useState({ data: hoje(3), observacao: '' })
  const [lote, setLote] = useState<number[]>([])
  const [agendar, setAgendar] = useState<any>(null)
  const aprovados = c.ambientes_detalhe.filter((a: any) => a.situacao === 'APROVADO')
  const pendentes = c.ambientes_detalhe.filter((a: any) => !['APROVADO', 'PASSADO'].includes(a.situacao))
  const loteAtivo = c.passagens.find((p: any) => ['AGUARDANDO_GERENTE', 'APROVADA', 'AGENDADA'].includes(p.estado))
  const libPendente = c.liberacoes.find((l: any) => l.estado === 'AGUARDANDO_GERENTE')
  return (
    <>
      <div className="cards">
        <div className="card kpi"><div className="rotulo">Aprovados</div><div className="valor">{aprovados.length + c.passados}</div></div>
        <div className="card kpi"><div className="rotulo">Pendentes</div><div className="valor">{pendentes.length}</div></div>
        <div className="card kpi"><div className="rotulo">Etapas</div><div className="valor">{c.liberacao_etapas ? rotuloCodigo(c.liberacao_etapas) : 'Não liberadas'}</div></div>
        <div className="card kpi"><div className="rotulo">Pasta</div><div className="valor">{rotuloCodigo(c.situacao_pasta)}</div></div>
      </div>
      {!c.completude.completo && <div className="aviso">Documentação incompleta para a pasta: {c.completude.faltam.join(', ')}</div>}

      {c.permissoes.passagem && !c.liberacao_etapas && aprovados.length > 0 && pendentes.length > 0 && !libPendente && (
        <div className="card"><strong>Liberação antecipada das próximas etapas</strong>
          <p className="muted">{aprovados.length} aprovado(s) e {pendentes.length} pendente(s). A gerência decide; os pendentes não viram aprovados.</p>
          <div className="form"><label className="span4">Justificativa (mínimo 10 caracteres)<textarea rows={2} value={justificativa} onChange={e => setJustificativa(e.target.value)} /></label></div>
          <div className="botoes"><button className="primario" disabled={justificativa.trim().length < 10}
            onClick={() => acao(`${E}/contratos/${c.id}/liberacao`, { body: { justificativa } }, 'Pedido de liberação enviado à gerência')}>Pedir liberação</button></div>
        </div>)}
      {libPendente && <div className="aviso">Liberação {libPendente.numero} aguardando a gerência.</div>}

      {c.permissoes.passagem && c.todos_aprovados && !loteAtivo && c.passados === 0 && (
        <div className="card"><strong>Passagem integral</strong>
          <div className="form">
            <label className="span1">Data<input type="date" min={hoje()} value={integral.data} onChange={e => setIntegral({ ...integral, data: e.target.value })} /></label>
            <label className="span3">Observações<input value={integral.observacao} onChange={e => setIntegral({ ...integral, observacao: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={() => acao(`${E}/contratos/${c.id}/passagem-integral`, { body: { data: integral.data, observacao: integral.observacao || null } }, 'Passagem agendada')}>Agendar passagem</button></div>
        </div>)}

      {c.permissoes.passagem && c.liberacao_etapas && !loteAtivo && aprovados.length > 0 && (!c.todos_aprovados || c.passados > 0) && (
        <div className="card"><strong>Passagem parcial (lote)</strong>
          <p className="muted">Só ambientes aprovados e ainda não passados. A gerência aprova cada lote.</p>
          <div className="chips">{aprovados.map((a: any) => <button key={a.id} className={`chip${lote.includes(a.id) ? ' on' : ''}`}
            onClick={() => setLote(lote.includes(a.id) ? lote.filter(x => x !== a.id) : [...lote, a.id])}>{a.nome}</button>)}</div>
          <div className="form"><label className="span4">Justificativa (mínimo 10 caracteres)<textarea rows={2} value={justificativa} onChange={e => setJustificativa(e.target.value)} /></label></div>
          <div className="botoes"><button className="primario" disabled={!lote.length || justificativa.trim().length < 10}
            onClick={async () => { if (await acao(`${E}/contratos/${c.id}/passagem-parcial`, { body: { ambiente_ids: lote, justificativa } }, 'Lote enviado à gerência')) setLote([]) }}>Pedir lote</button></div>
        </div>)}

      <h2>Passagens</h2>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Tipo</th><th>Estado</th><th>Data</th><th>Ambientes</th><th>Parecer</th><th></th></tr></thead>
        <tbody>{c.passagens.map((p: any) => (
          <tr key={p.id}><td>{p.numero}</td><td>{rotuloCodigo(p.tipo)}</td><td><Situacao s={p.estado} /></td>
            <td>{p.realizada_em ? `Realizada ${dataBR(p.realizada_em)}` : dataBR(p.data_agendada)}</td>
            <td style={{ whiteSpace: 'normal' }}>{p.ambientes.join(', ')}</td><td>{p.parecer ?? ''}</td>
            <td className="acoes">
              {p.estado === 'APROVADA' && c.permissoes.passagem && <button className="pequeno primario" onClick={() => setAgendar({ ...p, data: hoje(3), observacao: '' })}>Agendar</button>}
              {p.estado === 'AGENDADA' && c.permissoes.realizar_passagem && <button className="pequeno primario" onClick={() => acao(`${E}/passagens/${p.id}/realizar`, { body: { versao: p.versao } }, 'Passagem realizada')}>Marcar realizada</button>}
            </td></tr>))}</tbody>
      </table>{c.passagens.length === 0 && <div className="vazio">Nenhuma passagem.</div>}</div>
      <h2>Liberações</h2>
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Estado</th><th>Aprovados</th><th>Pendentes</th><th>Justificativa</th><th>Parecer</th></tr></thead>
        <tbody>{c.liberacoes.map((l: any) => <tr key={l.id}><td>{l.numero}</td><td><Situacao s={l.estado} /></td><td>{l.aprovados}</td>
          <td>{l.pendentes}</td><td style={{ whiteSpace: 'normal' }}>{l.justificativa}</td><td>{l.parecer ?? ''}</td></tr>)}</tbody>
      </table></div>
      {agendar && (
        <Modal titulo={`Agendar ${agendar.numero}`} onFechar={() => setAgendar(null)} estreito>
          <div className="form">
            <label className="span2">Data<input type="date" min={hoje()} value={agendar.data} onChange={e => setAgendar({ ...agendar, data: e.target.value })} /></label>
            <label className="span4">Observação<input value={agendar.observacao} onChange={e => setAgendar({ ...agendar, observacao: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" onClick={async () => {
            if (await acao(`${E}/passagens/${agendar.id}/agendar`, { body: { data: agendar.data, observacao: agendar.observacao || null, versao: agendar.versao } }, 'Lote agendado')) setAgendar(null) }}>Agendar</button></div>
        </Modal>
      )}
    </>
  )
}

function Alteracoes({ c, ref_, acao }: { c: any; ref_: Ref; acao: any }) {
  const [nova, setNova] = useState<any>(null)
  const elegiveis = c.ambientes_detalhe.filter((a: any) => ['APROVADO', 'PASSADO'].includes(a.situacao))
  return (
    <>
      {!c.liberacao_etapas && <p className="muted">Alterações de projeto são registradas depois da liberação das próximas etapas.</p>}
      {c.permissoes.alteracoes && c.liberacao_etapas && elegiveis.length > 0 && <div className="botoes" style={{ justifyContent: 'flex-start' }}>
        <button className="primario" onClick={() => setNova({ ambiente_id: elegiveis[0].id, categoria: 'SOLICITACAO_CLIENTE', descricao: '', impacto: '', evidencia: '' })}>Registrar alteração</button></div>}
      <TabelaAlteracoes lista={c.alteracoes} acao={acao} />
      {nova && (
        <Modal titulo="Nova alteração de projeto" onFechar={() => setNova(null)}>
          <div className="form">
            <label className="span2">Ambiente<select value={nova.ambiente_id} onChange={e => setNova({ ...nova, ambiente_id: Number(e.target.value) })}>
              {elegiveis.map((a: any) => <option key={a.id} value={a.id}>{a.nome}</option>)}</select></label>
            <label className="span2">Categoria<select value={nova.categoria} onChange={e => setNova({ ...nova, categoria: e.target.value })}>
              {Object.entries(ref_.categorias_alteracao).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
            <label className="span4">Descrição (mínimo 10 caracteres)<textarea rows={3} value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
            <label className="span4">Impacto<input value={nova.impacto} onChange={e => setNova({ ...nova, impacto: e.target.value })} /></label>
            <label className="span4">Evidência (referência ou link)<input value={nova.evidencia} onChange={e => setNova({ ...nova, evidencia: e.target.value })} /></label>
          </div>
          <div className="botoes"><button className="primario" disabled={nova.descricao.trim().length < 10} onClick={async () => {
            if (await acao(`${E}/contratos/${c.id}/alteracoes`, { body: { ...nova, impacto: nova.impacto || null, evidencia: nova.evidencia || null } }, 'Alteração registrada')) setNova(null) }}>Registrar</button></div>
        </Modal>
      )}
    </>
  )
}

export function TabelaAlteracoes({ lista, acao, mostrarContrato, podeMudar }: { lista: any[]; acao: any; mostrarContrato?: boolean; podeMudar?: boolean }) {
  const proximos: Record<string, string[]> = { REGISTRADA: ['EM_ANALISE', 'APLICADA', 'DESCARTADA'], EM_ANALISE: ['APLICADA', 'DESCARTADA'] }
  return (
    <div className="tabela"><table>
      <thead><tr>{mostrarContrato && <th>Contrato</th>}<th>Data</th><th>Ambiente</th><th>Versão</th><th>Categoria</th><th>Responsabilidade</th>
        <th>Descrição</th><th>Impacto</th><th>Perfil</th><th>Estado</th><th></th></tr></thead>
      <tbody>{lista.map(a => (
        <tr key={a.id}>{mostrarContrato && <td><Link to={`${E}/contratos/${a.contrato_id}`}>{a.contrato}</Link></td>}
          <td>{dataBR(a.data)}</td><td>{a.ambiente}</td><td>{a.versao_anterior} → {a.versao_nova}</td><td>{a.categoria_nome}</td>
          <td>{a.responsabilidade}</td><td style={{ whiteSpace: 'normal' }}>{a.descricao}</td><td style={{ whiteSpace: 'normal' }}>{a.impacto ?? ''}</td>
          <td>{rotuloCodigo(a.perfil)}</td><td><Situacao s={a.estado} /></td>
          <td className="acoes">{podeMudar !== false && (proximos[a.estado] ?? []).map(e =>
            <button key={e} className="pequeno" onClick={() => acao(`${E}/alteracoes/${a.id}/estado`, { body: { estado: e, versao: a.versao } }, 'Situação atualizada')}>{rotuloCodigo(e)}</button>)}</td>
        </tr>))}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhuma alteração.</div>}</div>
  )
}

function DesviosContrato({ c, ref_, acao, carregar }: { c: any; ref_: Ref; acao: any; carregar: () => void }) {
  const [novo, setNovo] = useState(false)
  return (
    <>
      {c.permissoes.desvios && <div className="botoes" style={{ justifyContent: 'flex-start' }}><button className="primario" onClick={() => setNovo(true)}>Registrar desvio</button></div>}
      <TabelaDesvios lista={c.desvios} acao={acao} />
      {novo && <FormDesvio contratoId={c.id} ref_={ref_} fechar={() => setNovo(false)} salvo={() => { setNovo(false); carregar() }} />}
    </>
  )
}

export function TabelaDesvios({ lista, acao, mostrarContrato }: { lista: any[]; acao: any; mostrarContrato?: boolean }) {
  return (
    <div className="tabela"><table>
      <thead><tr>{mostrarContrato && <th>Contrato</th>}<th>Nº</th><th>Tipo</th><th>Prioridade</th><th>Prazo normal</th><th>Prazo especial</th>
        <th className="num">Dias antec.</th><th>Etapa</th><th>Ambientes</th><th>Estado</th><th>Cumpriu</th><th></th></tr></thead>
      <tbody>{lista.map(d => (
        <tr key={d.id}>{mostrarContrato && <td><Link to={`${E}/contratos/${d.contrato_id}`}>{d.contrato}</Link></td>}
          <td title={d.justificativa}>{d.numero}</td><td>{d.tipo_nome}</td><td><Situacao s={d.prioridade} /></td>
          <td>{dataBR(d.prazo_normal)}</td><td>{dataBR(d.prazo_especial)}</td><td className="num">{d.dias_antecipados ?? ''}</td>
          <td>{rotuloCodigo(d.etapa_afetada)}</td><td style={{ whiteSpace: 'normal' }}>{d.ambientes_afetados ?? ''}</td>
          <td><Situacao s={d.estado} /></td><td>{d.cumpriu_prazo == null ? '—' : d.cumpriu_prazo ? 'Sim' : 'Não'}</td>
          <td className="acoes">{d.estado === 'ABERTO' && <>
            <button className="pequeno primario" onClick={() => acao(`${E}/desvios/${d.id}/concluir`, { body: { versao: d.versao } }, 'Desvio concluído')}>Concluir</button>
            <button className="pequeno perigo" onClick={() => { const m = window.prompt('Motivo do cancelamento (mínimo 10 caracteres)'); if (m) acao(`${E}/desvios/${d.id}/cancelar`, { body: { motivo: m, versao: d.versao } }, 'Desvio cancelado') }}>Cancelar</button></>}</td>
        </tr>))}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Nenhum desvio.</div>}</div>
  )
}

export function FormDesvio({ contratoId, ref_, fechar, salvo }: { contratoId: number; ref_: Ref; fechar: () => void; salvo: () => void }) {
  const [f, setF] = useState<any>({ tipo: 'ANTECIPACAO_MEDICAO', motivo: '', justificativa: '', prioridade: 'MEDIA', prazo_normal: '',
    prazo_especial: '', ambientes_afetados: '', etapa_afetada: 'MEDICAO', impacto_agenda: '', fila_ultrapassada: 0,
    impacto_avaliado: false, responsavel_id: null })
  const [erro, setErro] = useState('')
  const campo = (k: string) => ({ value: f[k] ?? '', onChange: (e: any) => setF({ ...f, [k]: e.target.value }) })
  const salvar = async () => {
    try {
      setErro('')
      await api(`${E}/contratos/${contratoId}/desvios`, { body: { ...f, prazo_normal: f.prazo_normal || null, prazo_especial: f.prazo_especial || null,
        fila_ultrapassada: Number(f.fila_ultrapassada) || 0, responsavel_id: f.responsavel_id || null, ambientes_afetados: f.ambientes_afetados || null,
        impacto_agenda: f.impacto_agenda || null } })
      salvo()
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <Modal titulo="Registrar desvio de processo" onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label className="span2">Tipo<select {...campo('tipo')}>{Object.entries(ref_.tipos_desvio).filter(([k]) => !['LIBERACAO_ANTECIPADA', 'PASSAGEM_PARCIAL'].includes(k))
          .map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label className="span1">Prioridade<select {...campo('prioridade')}><option value="MEDIA">Média</option><option value="ALTA">Alta</option><option value="CRITICA">Crítica</option></select></label>
        <label className="span1">Etapa afetada<select {...campo('etapa_afetada')}>{ref_.etapas_desvio.map(e => <option key={e} value={e}>{rotuloCodigo(e)}</option>)}</select></label>
        <label className="span4">Motivo<input {...campo('motivo')} /></label>
        <label className="span4">Justificativa (mínimo 10 caracteres)<textarea rows={2} {...campo('justificativa')} /></label>
        <label className="span1">Prazo normal<input type="date" {...campo('prazo_normal')} /></label>
        <label className="span1">Prazo especial<input type="date" {...campo('prazo_especial')} /></label>
        <label className="span1">Fila ultrapassada<input type="number" min={0} {...campo('fila_ultrapassada')} /></label>
        <label className="span1">Responsável<select value={f.responsavel_id ?? ''} onChange={e => setF({ ...f, responsavel_id: Number(e.target.value) || null })}>
          <option value="">—</option>{[...ref_.gerentes, ...ref_.conferentes].map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
        <label className="span2">Ambientes afetados<input {...campo('ambientes_afetados')} /></label>
        <label className="span2">Impacto na agenda<input {...campo('impacto_agenda')} /></label>
        <label className="check span4"><input type="checkbox" checked={f.impacto_avaliado} onChange={e => setF({ ...f, impacto_avaliado: e.target.checked })} />
          Avaliei o impacto (obrigatório se ultrapassar a fila, exceder a capacidade ou cair fora do calendário)</label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Registrar</button></div>
    </Modal>
  )
}

function Historico({ id }: { id: number }) {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api<any[]>(`${E}/contratos/${id}/eventos`).then(setLista).catch(() => undefined) }, [id])
  return (
    <div className="tabela"><table>
      <thead><tr><th>Quando</th><th>Quem</th><th>Perfil</th><th>Item</th><th>Ação</th><th>Detalhe</th></tr></thead>
      <tbody>{lista.map((e, i) => <tr key={i}><td>{new Date(e.data).toLocaleString('pt-BR')}</td><td>{e.usuario}</td><td>{rotuloCodigo(e.perfil ?? '')}</td>
        <td>{rotuloCodigo(e.entidade)}</td><td>{rotuloCodigo(e.acao)}</td><td style={{ whiteSpace: 'normal' }}>{e.detalhe ?? ''}</td></tr>)}</tbody>
    </table>{lista.length === 0 && <div className="vazio">Sem eventos.</div>}</div>
  )
}

// ---- relatório A4 -------------------------------------------------------------------------------------------------

export function RelatorioContrato() {
  const { id } = useParams()
  const [r, setR] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${E}/contratos/${id}/relatorio`).then(setR).catch(e => setErro(e.message)) }, [id])
  if (!r) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  return (
    <div className="relatorio-a4">
      <div className="nao-imprimir botoes" style={{ justifyContent: 'flex-start' }}>
        <Link className="botao" to={`${E}/contratos/${r.id}`}>Voltar</Link><button className="primario" onClick={() => window.print()}>Imprimir / salvar PDF</button></div>
      <header><h1>Relatório técnico — {r.numero_cadastro}</h1>
        <p>Cliente: <strong>{r.cliente}</strong> · Contrato: {r.numero_contrato ?? '—'} · Consultor: {r.consultor} · Projetista: {r.projetista ?? '—'}</p>
        <p>Obra: {r.em_obra ? 'em obra' : 'sem obra'} · {r.endereco_montagem ?? 'sem endereço'} · Responsável: {r.responsavel_obra ?? '—'} ({r.contato_obra ?? '—'})</p>
        <p className="muted">Emitido em {new Date(r.emitido_em).toLocaleString('pt-BR')} por {r.emitido_por}</p></header>
      <h2>Ambientes</h2>
      <table><thead><tr><th>Ambiente</th><th>Valor</th><th>Situação</th><th>Vistoria</th><th>Medição</th><th>Passado</th></tr></thead>
        <tbody>{r.ambientes_detalhe.map((a: any) => <tr key={a.id}><td>{a.nome}</td><td>{a.valor != null ? brl(a.valor) : '—'}</td>
          <td>{SITUACOES_AMB[a.situacao] ?? a.situacao}</td><td>{dataBR(a.vistoria_aprovada_em)}</td><td>{dataBR(a.medicao_aprovada_em)}</td><td>{dataBR(a.passado_em)}</td></tr>)}</tbody></table>
      {r.visitas.map((v: any) => (
        <section key={v.id} className="quebra">
          <h2>{v.numero} — {rotuloCodigo(v.etapa)} {v.data_confirmada ? `em ${dataBR(v.data_confirmada)} ${v.hora_confirmada}` : ''} ({rotuloCodigo(v.estado)})</h2>
          <p>Conferente: {v.conferente ?? '—'}</p>
          {v.detalhes.filter((d: any) => d.execucao).map((d: any) => {
            const e = d.execucao
            const itens = Object.fromEntries(v.checklist.map((i: any) => [i.id, i.descricao]))
            return (
              <div key={d.ambiente.id} className="bloco-relatorio">
                <h3>{d.ambiente.nome} — {rotuloCodigo(e.resultado ?? '')}</h3>
                {e.motivo_nao_realizado && <p>Não realizado: {e.motivo_nao_realizado}</p>}
                {e.pendencias && <p>Pendências: {e.pendencias}</p>}
                {e.acesso_tipo && <p>Acesso: {e.acesso_tipo}, pavimento {e.acesso_pavimento}{e.acesso_elevador ? ', elevador' : ''}{e.acesso_escada ? ', escada' : ''}
                  {e.acesso_porta_largura_mm ? `, porta ${e.acesso_porta_largura_mm} mm` : ''}</p>}
                {e.itens.length > 0 && <table><thead><tr><th>Item</th><th>Resposta</th><th>Observação / motivo</th></tr></thead>
                  <tbody>{e.itens.map((i: any) => <tr key={i.item_id}><td>{itens[i.item_id]}</td><td>{i.resposta ?? '—'}</td><td>{i.motivo_reprovacao || i.observacao || ''}</td></tr>)}</tbody></table>}
                {e.medidas.length > 0 && <table><thead><tr><th>Medida</th><th>mm</th></tr></thead>
                  <tbody>{e.medidas.map((m: any, k: number) => <tr key={k}><td>{m.titulo}</td><td>{Number(m.valor_mm).toLocaleString('pt-BR')}</td></tr>)}</tbody></table>}
                {e.arquivos.length > 0 && <p className="muted">Evidências: {e.arquivos.map((f: any) => `${rotuloCodigo(f.tipo)} ${f.nome}`).join(' · ')}</p>}
              </div>)
          })}
        </section>))}
      {r.alteracoes.length > 0 && <><h2>Alterações de projeto</h2>
        <table><thead><tr><th>Data</th><th>Ambiente</th><th>Versão</th><th>Categoria</th><th>Descrição</th><th>Estado</th></tr></thead>
          <tbody>{r.alteracoes.map((a: any) => <tr key={a.id}><td>{dataBR(a.data)}</td><td>{a.ambiente}</td><td>{a.versao_anterior}→{a.versao_nova}</td>
            <td>{a.categoria_nome}</td><td>{a.descricao}</td><td>{rotuloCodigo(a.estado)}</td></tr>)}</tbody></table></>}
    </div>
  )
}
