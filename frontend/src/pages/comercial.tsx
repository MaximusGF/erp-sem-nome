import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import Modal from '../components/Modal'

type Marca = {
  id: number; codigo: string; nome: string; fluxo: string; coligada_id: number
  exige_revisao_tecnica: boolean | null; exige_medicao: boolean | null
  exige_conferencia_lote: boolean | null; exige_medidas_item: boolean | null
  entrada_antes_da_compra: boolean | null; permite_mostruario: boolean | null
  margem_minima: number | null; ativo: boolean
}
type Resumo = {
  id: number; numero: number; versao: number; tipo_documento: string; dossie_id: number; estado: string
  marca: string | null; marca_id: number; coligada_id: number; cliente_id: number; vendedor_id: number
  valor_liquido: number; margem_percentual: number; origem: string; previsao_entrega: string | null
  pendencias: number
}
type Detalhe = {
  formalizacao: Resumo
  fluxo: Record<string, any>
  etapa_atual: string
  timeline: { data: string | null; etapa: string; setor: string; estado: string
    responsavel_id: number | null; informacao: string | null }[]
  documentos: { tipo: string; sistema_dono: string; identificador: string; valor: number | null
    data: string | null; situacao: string | null }[]
  pendencias: { setor: string; tipo: string; descricao: string; estado: string; criticidade: string
    proxima_acao: string | null }[]
  participantes: { papel: string; nome: string; percentual: number; previsto: number; apurado: number
    estado: string }[]
  execucoes: { id: number; tipo: string; etapa: number; data_prevista: string | null
    data_execucao: string | null; situacao: string; aceite_cliente: string | null
    ocorrencia: string | null }[]
  revisoes: { id: number; ambiente_id: number | null; situacao: string; divergencias: string | null
    exige_aditivo: boolean; aditivo_id: number | null }[]
  medicoes: { id: number; ambiente_id: number | null; situacao: string; data_execucao: string | null }[]
  itens: { item: number; ambiente_id: number | null; descricao: string; quantidade: number
    unidade: string; valor_total: number; origem_atendimento: string; margem_percentual: number
    reservada: number; comprada: number; entregue: number; aceita: number; avariada: number
    previsao_entrega: string | null }[]
}
type Pendencia = {
  pendencia_id: number; formalizacao_id: number; formalizacao: string; marca: string | null
  cliente_id: number; estado_formalizacao: string; valor: number; setor: string; tipo: string
  pendencia: string; proxima_acao: string | null; criticidade: string; responsavel_id: number | null
  prazo: string | null; atrasada: boolean; estado: string; resolucao: string | null
}

const CLASSE: Record<string, string> = {
  RASCUNHO: 'ABERTO', EM_CONFERENCIA: 'EM_APROVACAO', AGUARDANDO_DOCUMENTACAO: 'EM_APROVACAO',
  APROVACAO_COMERCIAL: 'EM_APROVACAO', APROVACAO_FINANCEIRA: 'EM_APROVACAO',
  AGUARDANDO_ASSINATURA: 'APROVADO', REVISAO_TECNICA: 'APROVADO', LIBERADA: 'APROVADO',
  EM_SUPRIMENTOS: 'EM_COTACAO', EM_EXPEDICAO: 'EM_COTACAO', EM_ENTREGA: 'PARCIAL',
  EM_MONTAGEM: 'PARCIAL', CONCLUIDA: 'FATURADO', DEVOLVIDA: 'APROVADO', REPROVADA: 'CANCELADO',
  CANCELADA: 'CANCELADO', DISTRATADA: 'CANCELADO', CRITICA: 'CANCELADO', ALTA: 'APROVADO',
}
const Marca_ = ({ e }: { e: string }) => <span className={`status ${CLASSE[e] ?? ''}`}>{e}</span>

// ---- painel + pendências entre setores ---------------------------------------------

export function PainelComercial() {
  const [painel, setPainel] = useState<any>(null)
  const [pendencias, setPendencias] = useState<Pendencia[]>([])
  const [filtro, setFiltro] = useState({ setor: '', criticidade: '' })
  const [resolvendo, setResolvendo] = useState<Pendencia | null>(null)
  const [resolucao, setResolucao] = useState({ resolucao: '', devolver_para: '' })
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api('/comercial/painel').then(setPainel).catch(e => setErro(e.message))
    const qs = new URLSearchParams()
    if (filtro.setor) qs.set('setor', filtro.setor)
    if (filtro.criticidade) qs.set('criticidade', filtro.criticidade)
    api<Pendencia[]>(`/comercial/pendencias?${qs}`).then(setPendencias).catch(e => setErro(e.message))
  }, [filtro])

  useEffect(() => { carregar() }, [carregar])

  const assumir = async (p: Pendencia) => {
    try { await api(`/comercial/pendencias/${p.pendencia_id}/assumir`, { method: 'POST' }); carregar() }
    catch (e: any) { setErro(e.message) }
  }

  const resolver = async () => {
    if (!resolvendo) return
    try {
      setErro(''); setOk('')
      await api(`/comercial/pendencias/${resolvendo.pendencia_id}/resolver`, { method: 'POST', body: {
        resolucao: resolucao.resolucao, devolver_para: resolucao.devolver_para || null } })
      setOk('Pendência resolvida')
      setResolvendo(null)
      setResolucao({ resolucao: '', devolver_para: '' })
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const SETORES = ['COMERCIAL', 'FINANCEIRO', 'CREDITO', 'ESTOQUE', 'COMPRAS', 'FISCAL',
    'REVISAO_TECNICA', 'LOGISTICA', 'MONTAGEM', 'POS_VENDA', 'CADASTRO', 'INTEGRACAO']

  return (
    <>
      <div className="topo"><h1>Central comercial — carteira e pendências</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      {painel && (
        <>
          <div className="cards">
            <div className="card kpi"><div className="rotulo">Formalizações</div><div className="valor">{painel.formalizacoes}</div></div>
            <div className="card kpi"><div className="rotulo">Carteira aberta</div><div className="valor">{brl(painel.carteira_aberta)}</div></div>
            <div className="card kpi"><div className="rotulo">Minhas</div><div className="valor">{painel.minhas}</div></div>
            <div className="card kpi alerta"><div className="rotulo">Pendências abertas</div><div className="valor">{painel.pendencias_abertas}</div></div>
            <div className="card kpi alerta"><div className="rotulo">Atrasadas</div><div className="valor">{painel.pendencias_atrasadas}</div></div>
            <div className="card kpi"><div className="rotulo">Dossiês</div><div className="valor">{painel.dossies}</div></div>
          </div>
          <div className="duas-colunas" style={{ marginBottom: 16 }}>
            <div className="card">
              <strong>Carteira por marca</strong>
              <div className="tabela" style={{ marginTop: 8 }}>
                <table>
                  <thead><tr><th>Marca</th><th className="num">Formalizações</th><th className="num">Em aberto</th></tr></thead>
                  <tbody>{(painel.por_marca ?? []).map((b: any) => (
                    <tr key={b.marca}><td>{b.marca}</td><td className="num">{b.quantidade}</td>
                      <td className="num">{brl(b.valor)}</td></tr>))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="card">
              <strong>Pendências por setor</strong>
              <div className="chips" style={{ marginTop: 8 }}>
                {Object.entries(painel.pendencias_por_setor ?? {}).map(([setor, qtd]) => (
                  <button key={setor} className={`chip${filtro.setor === setor ? ' on' : ''}`}
                    onClick={() => setFiltro({ ...filtro, setor: filtro.setor === setor ? '' : setor })}>
                    {setor}: {String(qtd)}
                  </button>
                ))}
              </div>
              <strong style={{ display: 'block', marginTop: 12 }}>Formalizações por estado</strong>
              <div className="chips" style={{ marginTop: 8 }}>
                {Object.entries(painel.por_estado ?? {}).map(([estado, qtd]) => (
                  <span key={estado} className="chip">{estado}: {String(qtd)}</span>))}
              </div>
            </div>
          </div>
        </>
      )}

      <div className="filtros">
        <label>Setor
          <select value={filtro.setor} onChange={e => setFiltro({ ...filtro, setor: e.target.value })}>
            <option value="">Todos</option>
            {SETORES.map(s => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label>Criticidade
          <select value={filtro.criticidade}
            onChange={e => setFiltro({ ...filtro, criticidade: e.target.value })}>
            <option value="">Todas</option>
            {['BAIXA', 'MEDIA', 'ALTA', 'CRITICA'].map(c => <option key={c}>{c}</option>)}
          </select>
        </label>
      </div>

      <div className="tabela">
        <table>
          <thead><tr><th>Formalização</th><th>Marca</th><th>Setor</th><th>Pendência</th>
            <th>Próxima ação</th><th>Criticidade</th><th>Prazo</th><th className="num">Valor</th>
            <th>Estado</th><th></th></tr></thead>
          <tbody>
            {pendencias.map(p => (
              <tr key={p.pendencia_id} className={p.atrasada ? 'vencido' : undefined}>
                <td>{p.formalizacao}</td><td>{p.marca ?? '—'}</td><td>{p.setor}</td>
                <td style={{ whiteSpace: 'normal' }}>{p.pendencia}</td>
                <td style={{ whiteSpace: 'normal' }}>{p.proxima_acao ?? '—'}</td>
                <td><Marca_ e={p.criticidade} /></td>
                <td>{dataBR(p.prazo)}</td><td className="num">{brl(p.valor)}</td>
                <td>{p.estado}</td>
                <td className="acoes">
                  {p.estado === 'ABERTA' && <button className="pequeno" onClick={() => assumir(p)}>Assumir</button>}
                  <button className="pequeno primario" onClick={() => setResolvendo(p)}>Resolver</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {pendencias.length === 0 && <div className="vazio">Nenhuma pendência com esses filtros.</div>}
      </div>

      {resolvendo && (
        <Modal titulo={`Resolver pendência — ${resolvendo.setor}`} onFechar={() => setResolvendo(null)}>
          <p className="muted">{resolvendo.pendencia}</p>
          <div className="form">
            <label className="span4">O que foi feito
              <textarea rows={2} value={resolucao.resolucao}
                onChange={e => setResolucao({ ...resolucao, resolucao: e.target.value })} /></label>
            <label className="span2">Devolver para (opcional)
              <select value={resolucao.devolver_para}
                onChange={e => setResolucao({ ...resolucao, devolver_para: e.target.value })}>
                <option value="">Não devolver</option>
                {SETORES.map(s => <option key={s}>{s}</option>)}
              </select></label>
          </div>
          <div className="botoes">
            <button className="primario" disabled={resolucao.resolucao.trim().length < 3}
              onClick={resolver}>Resolver</button>
          </div>
        </Modal>
      )}
    </>
  )
}

// ---- dossiês ------------------------------------------------------------------------

export function Dossies() {
  const [lista, setLista] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [abrindo, setAbrindo] = useState<number | null>(null)
  const [clientes, setClientes] = useState<any[]>([])
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    api<any[]>('/comercial/dossies').then(setLista).catch(e => setErro(e.message))
  }, [])

  useEffect(() => {
    carregar()
    api<any[]>('/cadastros/parceiros').then(setClientes).catch(() => undefined)
  }, [carregar])

  const salvar = async () => {
    try {
      setErro('')
      await api('/comercial/dossies', { body: {
        ...novo, ambientes: novo.ambientes.filter((a: any) => a.nome.trim()) } })
      setNovo(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo">
        <h1>Dossiês de projeto</h1>
        <button className="primario" onClick={() => setNovo({
          cliente_id: clientes[0]?.id, nome_projeto: '', tipo_projeto: 'RESIDENCIAL',
          endereco_obra: '', uf: '', arquiteto_id: null, previsao_conclusao: '',
          ambientes: [{ ordem: 1, nome: '' }], especificadores: [] })}>Novo dossiê</button>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        O dossiê é o vínculo One Stop Shop: um projeto do cliente, várias marcas e várias empresas do
        grupo. Cada marca formaliza a sua venda, com o seu CNPJ, contrato e títulos — o dossiê consolida.
      </p>
      <div className="tabela">
        <table>
          <thead><tr><th>Código</th><th>Projeto</th><th>Tipo</th><th className="num">Ambientes</th>
            <th className="num">Formalizações</th><th className="num">Valor</th><th>Origem</th><th></th></tr></thead>
          <tbody>
            {lista.map(d => (
              <tr key={d.id}>
                <td>{d.codigo}</td><td>{d.nome_projeto}</td><td>{d.tipo_projeto}</td>
                <td className="num">{d.ambientes}</td><td className="num">{d.formalizacoes}</td>
                <td className="num">{brl(d.valor_total)}</td><td>{d.origem}</td>
                <td className="acoes"><button className="pequeno" onClick={() => setAbrindo(d.id)}>Carteira</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhum dossiê.</div>}
      </div>

      {abrindo && <CarteiraDossie id={abrindo} fechar={() => setAbrindo(null)} />}

      {novo && (
        <Modal titulo="Novo dossiê de projeto" onFechar={() => setNovo(null)} largo>
          <div className="form">
            <label className="span2">Cliente
              <select value={novo.cliente_id ?? ''}
                onChange={e => setNovo({ ...novo, cliente_id: Number(e.target.value) })}>
                {clientes.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}
              </select></label>
            <label className="span2">Projeto / obra
              <input value={novo.nome_projeto}
                onChange={e => setNovo({ ...novo, nome_projeto: e.target.value })} /></label>
            <label className="span1">Tipo
              <select value={novo.tipo_projeto}
                onChange={e => setNovo({ ...novo, tipo_projeto: e.target.value })}>
                {['RESIDENCIAL', 'CORPORATIVO', 'REFORMA', 'OUTRO'].map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span2">Endereço da obra
              <input value={novo.endereco_obra}
                onChange={e => setNovo({ ...novo, endereco_obra: e.target.value })} /></label>
            <label className="span1">UF
              <input maxLength={2} value={novo.uf}
                onChange={e => setNovo({ ...novo, uf: e.target.value.toUpperCase() })} /></label>
            <label className="span2">Arquiteto (parceiro)
              <select value={novo.arquiteto_id ?? ''}
                onChange={e => setNovo({ ...novo, arquiteto_id: e.target.value ? Number(e.target.value) : null })}>
                <option value="">—</option>
                {clientes.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}
              </select></label>
            <label className="span2">Previsão de conclusão
              <input type="date" value={novo.previsao_conclusao}
                onChange={e => setNovo({ ...novo, previsao_conclusao: e.target.value })} /></label>
          </div>
          <h2 style={{ marginTop: 16 }}>Ambientes</h2>
          <div className="tabela">
            <table>
              <thead><tr><th>#</th><th>Nome</th><th className="num">Área m²</th><th></th></tr></thead>
              <tbody>
                {novo.ambientes.map((a: any, i: number) => (
                  <tr key={i}>
                    <td><input style={{ width: 60 }} type="number" value={a.ordem}
                      onChange={e => setNovo({ ...novo, ambientes: novo.ambientes.map((x: any, k: number) =>
                        k === i ? { ...x, ordem: Number(e.target.value) } : x) })} /></td>
                    <td><input value={a.nome} onChange={e => setNovo({ ...novo,
                      ambientes: novo.ambientes.map((x: any, k: number) =>
                        k === i ? { ...x, nome: e.target.value } : x) })} /></td>
                    <td><input style={{ width: 90 }} type="number" value={a.area_m2 ?? ''}
                      onChange={e => setNovo({ ...novo, ambientes: novo.ambientes.map((x: any, k: number) =>
                        k === i ? { ...x, area_m2: e.target.value ? Number(e.target.value) : null } : x) })} /></td>
                    <td className="acoes"><button className="pequeno perigo"
                      onClick={() => setNovo({ ...novo,
                        ambientes: novo.ambientes.filter((_: any, k: number) => k !== i) })}>Remover</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="botoes">
            <button onClick={() => setNovo({ ...novo,
              ambientes: [...novo.ambientes, { ordem: novo.ambientes.length + 1, nome: '' }] })}>
              Adicionar ambiente</button>
            <button className="primario" onClick={salvar}>Salvar dossiê</button>
          </div>
        </Modal>
      )}
    </>
  )
}

function CarteiraDossie({ id, fechar }: { id: number; fechar: () => void }) {
  const [carteira, setCarteira] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    api(`/comercial/dossies/${id}`).then(setCarteira).catch(e => setErro(e.message))
  }, [id])
  if (!carteira) return <Modal titulo={`Dossiê ${id}`} onFechar={fechar}>
    {erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>}</Modal>
  return (
    <Modal titulo={`${carteira.dossie.codigo} — ${carteira.dossie.projeto}`} onFechar={fechar} largo>
      <p className="muted">
        <Marca_ e={carteira.status_consolidado} /> · marcas: {carteira.marcas_participantes.join(', ') || '—'} ·
        empresas: {carteira.empresas_participantes.join(', ') || '—'} · total {brl(carteira.valor_total)} ·
        recebido {brl(carteira.valor_recebido)} · {carteira.pendencias_abertas} pendência(s)
      </p>
      <h2>Ambientes</h2>
      <div className="chips">
        {carteira.ambientes.map((a: any) => (
          <span key={a.id} className="chip">{a.nome}{a.area_m2 ? ` · ${num(a.area_m2, 2)} m²` : ''}</span>))}
      </div>
      <h2 style={{ marginTop: 16 }}>Formalizações do projeto</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Marca</th><th>Empresa</th><th>Estado</th><th className="num">Valor</th>
            <th className="num">Margem</th><th className="num">Pendências</th></tr></thead>
          <tbody>
            {carteira.formalizacoes.map((f: any) => (
              <tr key={f.id}>
                <td>{f.numero}/{f.versao}</td><td>{f.marca ?? '—'}</td><td>{f.coligada_id}</td>
                <td><Marca_ e={f.estado} /></td><td className="num">{brl(f.valor_liquido)}</td>
                <td className="num">{num(f.margem_percentual, 2)}%</td>
                <td className="num">{f.pendencias}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Modal>
  )
}

// ---- formalizações -------------------------------------------------------------------

// Estados da formalização com nome legível e a macroetapa de cada um (só apresentação: as transições continuam no backend).
const ROTULO_ESTADO: Record<string, string> = {
  RASCUNHO: 'Rascunho', EM_CONFERENCIA: 'Em conferência', AGUARDANDO_DOCUMENTACAO: 'Aguardando documentação',
  APROVACAO_COMERCIAL: 'Aprovação comercial', APROVACAO_FINANCEIRA: 'Aprovação financeira',
  AGUARDANDO_ASSINATURA: 'Aguardando assinatura', REVISAO_TECNICA: 'Revisão técnica', LIBERADA: 'Liberada',
  EM_SUPRIMENTOS: 'Em suprimentos', EM_EXPEDICAO: 'Em expedição', EM_ENTREGA: 'Em entrega', EM_MONTAGEM: 'Em montagem',
  CONCLUIDA: 'Concluída', DEVOLVIDA: 'Devolvida', CANCELADA: 'Cancelada', DISTRATADA: 'Distratada', REPROVADA: 'Reprovada',
}
const rotuloEstado = (e: string) => ROTULO_ESTADO[e] ?? e.charAt(0) + e.slice(1).toLowerCase().replace(/_/g, ' ')
const Estado = ({ e }: { e: string }) => <span className={`status ${CLASSE[e] ?? ''}`}>{rotuloEstado(e)}</span>

const ETAPAS: { nome: string; estados: string[] }[] = [
  { nome: 'Preparação', estados: ['RASCUNHO', 'DEVOLVIDA'] },
  { nome: 'Conferência', estados: ['EM_CONFERENCIA', 'AGUARDANDO_DOCUMENTACAO'] },
  { nome: 'Aprovações', estados: ['APROVACAO_COMERCIAL', 'APROVACAO_FINANCEIRA'] },
  { nome: 'Contrato', estados: ['AGUARDANDO_ASSINATURA'] },
  { nome: 'Liberação', estados: ['REVISAO_TECNICA', 'LIBERADA'] },
  { nome: 'Suprimentos', estados: ['EM_SUPRIMENTOS'] },
  { nome: 'Entrega e montagem', estados: ['EM_EXPEDICAO', 'EM_ENTREGA', 'EM_MONTAGEM'] },
  { nome: 'Concluída', estados: ['CONCLUIDA'] },
]
const ENCERRADOS = ['CANCELADA', 'DISTRATADA', 'REPROVADA']

const PROXIMO_PASSO: Record<string, string> = {
  RASCUNHO: 'Revise os itens e as condições e envie para a conferência.',
  DEVOLVIDA: 'A formalização voltou para ajuste: corrija o que foi apontado e envie de novo para a conferência.',
  EM_CONFERENCIA: 'Confira a documentação do cliente. Completa: siga para a aprovação. Faltando algo: marque “Falta documentação”.',
  AGUARDANDO_DOCUMENTACAO: 'Aguardando os documentos do cliente. Registre quando chegarem.',
  APROVACAO_COMERCIAL: 'Aprovação comercial das condições e da margem.',
  APROVACAO_FINANCEIRA: 'Liberação financeira: indique se a entrada já foi confirmada.',
  AGUARDANDO_ASSINATURA: 'Contrato pronto para assinatura: registre quando o cliente assinar.',
  REVISAO_TECNICA: 'Conclua a revisão técnica dos ambientes (abaixo) e libere a produção e os suprimentos.',
  LIBERADA: 'Libere produção e suprimentos; reserve o estoque e gere o pedido de venda quando couber.',
  EM_SUPRIMENTOS: 'Acompanhe as compras e os pedidos à fábrica; reserve o estoque e gere o pedido de venda quando couber.',
  EM_EXPEDICAO: 'Agende a entrega na aba “Entrega e montagem”.',
  EM_ENTREGA: 'Registre a execução da entrega e o aceite do cliente na aba “Entrega e montagem”.',
  EM_MONTAGEM: 'Registre a montagem e o aceite do cliente na aba “Entrega e montagem”.',
  CONCLUIDA: 'Formalização concluída. Comissões e títulos seguem disponíveis para consulta.',
  CANCELADA: 'Formalização cancelada — sem próxima ação.', DISTRATADA: 'Distrato registrado — sem próxima ação.',
  REPROVADA: 'Formalização reprovada — sem próxima ação.',
}

function LinhaEtapas({ estado }: { estado: string }) {
  const atual = ETAPAS.findIndex(e => e.estados.includes(estado))
  const encerrada = ENCERRADOS.includes(estado)
  return (
    <ol className="etapas" aria-label="Etapas da formalização">
      {ETAPAS.map((e, i) => {
        const situacao = encerrada ? 'futura' : i < atual ? 'feita' : i === atual ? 'atual' : 'futura'
        return (
          <li key={e.nome} className={`etapa ${situacao}`} aria-current={situacao === 'atual' ? 'step' : undefined}>
            <span className="marcador" aria-hidden="true">{situacao === 'feita' ? '✓' : i + 1}</span>
            <span className="nome">{e.nome}{situacao === 'atual' && <small>{rotuloEstado(estado)}</small>}</span>
          </li>
        )
      })}
    </ol>
  )
}

export function Formalizacoes() {
  const [lista, setLista] = useState<Resumo[] | null>(null)
  const [marcas, setMarcas] = useState<Marca[]>([])
  const [filtro, setFiltro] = useState({ estado: '', marca_id: '', minhas: false })
  const [comPendencia, setComPendencia] = useState(false)
  const [abrindo, setAbrindo] = useState<number | null>(null)
  const [erro, setErro] = useState('')

  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (filtro.estado) qs.set('estado', filtro.estado)
    if (filtro.marca_id) qs.set('marca_id', filtro.marca_id)
    if (filtro.minhas) qs.set('minhas', 'true')
    api<Resumo[]>(`/comercial/formalizacoes?${qs}`).then(setLista).catch(e => { setLista(l => l ?? []); setErro(e.message) })
  }, [filtro])

  useEffect(() => {
    carregar()
    api<Marca[]>('/comercial/marcas').then(setMarcas).catch(() => undefined)
  }, [carregar])

  const ESTADOS = ['RASCUNHO', 'EM_CONFERENCIA', 'AGUARDANDO_DOCUMENTACAO', 'APROVACAO_COMERCIAL',
    'APROVACAO_FINANCEIRA', 'AGUARDANDO_ASSINATURA', 'REVISAO_TECNICA', 'LIBERADA', 'EM_SUPRIMENTOS',
    'EM_EXPEDICAO', 'EM_ENTREGA', 'EM_MONTAGEM', 'CONCLUIDA', 'DEVOLVIDA', 'CANCELADA', 'DISTRATADA']
  const visiveis = (lista ?? []).filter(f => !comPendencia || f.pendencias > 0)

  return (
    <>
      <div className="topo">
        <div><h1>Formalização de vendas</h1>
          <p className="muted" style={{ margin: '4px 0 0' }}>Do rascunho à entrega: conferência, aprovações, contrato, suprimentos e montagem.</p></div>
        {lista && <span className="contagem">{visiveis.length} de {lista.length}</span>}
      </div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label>Fila / estado
          <select value={filtro.estado} onChange={e => setFiltro({ ...filtro, estado: e.target.value })} style={{ minWidth: 220 }}>
            <option value="">Todas</option>
            {ESTADOS.map(e => <option key={e} value={e}>{rotuloEstado(e)}</option>)}
          </select>
        </label>
        <label>Marca
          <select value={filtro.marca_id} onChange={e => setFiltro({ ...filtro, marca_id: e.target.value })}>
            <option value="">Todas</option>
            {marcas.map(m => <option key={m.id} value={m.id}>{m.codigo}</option>)}
          </select>
        </label>
        <label className="inline"><input type="checkbox" checked={filtro.minhas}
          onChange={e => setFiltro({ ...filtro, minhas: e.target.checked })} /> Somente as minhas</label>
        <label className="inline"><input type="checkbox" checked={comPendencia}
          onChange={e => setComPendencia(e.target.checked)} /> Só com pendências</label>
      </div>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Tipo</th><th>Marca</th><th>Dossiê</th><th>Estado</th>
            <th className="num">Valor</th><th className="num">Margem</th><th>Origem</th>
            <th className="num">Pendências</th><th><span className="sr-only">Ações</span></th></tr></thead>
          <tbody>
            {visiveis.map(f => (
              <tr key={f.id} className="clicavel" onClick={() => setAbrindo(f.id)}>
                <td>{f.numero}/{f.versao}</td><td>{f.tipo_documento}</td><td>{f.marca ?? '—'}</td>
                <td>{f.dossie_id}</td><td><Estado e={f.estado} /></td>
                <td className="num">{brl(f.valor_liquido)}</td>
                <td className="num">{num(f.margem_percentual, 2)}%</td>
                <td>{f.origem}</td>
                <td className="num">{f.pendencias > 0 ? <span className="status APROVADO">{f.pendencias}</span> : '—'}</td>
                <td className="acoes" onClick={e => e.stopPropagation()}><button className="pequeno" onClick={() => setAbrindo(f.id)}>Abrir</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {lista === null && <div style={{ padding: 16 }}><div className="esqueleto" role="status" aria-label="Carregando"><i /><i /><i /></div></div>}
        {lista !== null && visiveis.length === 0 && <div className="vazio">{lista.length ? 'Nenhuma formalização com pendências neste filtro.' : 'Nenhuma formalização neste filtro.'}</div>}
      </div>
      {abrindo && <DetalheFormalizacao id={abrindo} fechar={() => setAbrindo(null)} aoMudar={carregar} />}
    </>
  )
}

function DetalheFormalizacao({ id, fechar, aoMudar }: { id: number; fechar: () => void; aoMudar: () => void }) {
  const [d, setD] = useState<Detalhe | null>(null)
  const [validacao, setValidacao] = useState<any | null>(null)
  const [aba, setAba] = useState('fluxo')
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [contrato, setContrato] = useState({ numero: '', modelo: '', sistema_dono: 'ERP', assinantes: '' })
  // claude-1 — fechamento: pedido ao fornecedor (no ERP vira OC pelo Compras)
  const [pedidoForn, setPedidoForn] = useState<any>({ item: 1, quantidade: 1, sistema_dono: 'ERP', identificador: '',
    fornecedor_id: '', condicao_pagamento_id: '', preco_unitario: '', previsao: '' })
  const [fornecedores, setFornecedores] = useState<any[]>([])
  const [condicoesPag, setCondicoesPag] = useState<any[]>([])
  useEffect(() => {
    api<any[]>('/cadastros/parceiros?ativo=true&eh_fornecedor=true').then(setFornecedores).catch(() => undefined)
    api<any[]>('/cadastros/condicoes-pagamento?ativo=true').then(setCondicoesPag).catch(() => undefined)
  }, [])
  const [motivo, setMotivo] = useState('')
  const [autorizacao, setAutorizacao] = useState('')
  const [agendamento, setAgendamento] = useState({ tipo: 'ENTREGA', data_prevista: hoje(3), janela: '',
    prestador: '', etapa: 1 })

  const carregar = useCallback(() => {
    api<Detalhe>(`/comercial/formalizacoes/${id}`).then(setD).catch(e => setErro(e.message))
    api(`/comercial/formalizacoes/${id}/validar`).then(setValidacao).catch(() => undefined)
  }, [id])
  useEffect(() => { carregar() }, [carregar])

  const chamar = async (caminho: string, corpo?: unknown, mensagem = 'Feito') => {
    try {
      setErro(''); setOk('')
      await api(caminho, { method: 'POST', body: corpo })
      setOk(mensagem)
      carregar(); aoMudar()
    } catch (e: any) { setErro(e.message) }
  }

  if (!d) return <Modal titulo={`Formalização ${id}`} onFechar={fechar} largo>
    {erro ? <div className="erro">{erro}</div> : <div className="esqueleto" role="status" aria-label="Carregando"><i /><i /><i /></div>}</Modal>

  const f = d.formalizacao
  const base = `/comercial/formalizacoes/${id}`
  const pendAbertas = d.pendencias.filter(p => !['RESOLVIDA', 'CANCELADA'].includes(p.estado)).length
  const ABAS: [string, string][] = [['fluxo', 'Fluxo e ações'], ['itens', `Itens (${d.itens.length})`],
    ['timeline', 'Acompanhamento'], ['documentos', `Documentos (${d.documentos.length})`],
    ['pendencias', `Pendências${pendAbertas ? ` (${pendAbertas})` : ''}`],
    ['execucao', 'Entrega e montagem'], ['comissoes', 'Comissões']]
  const abaixoMinima = d.fluxo?.margem_minima != null && f.margem_percentual < d.fluxo.margem_minima
  const motivoCurto = motivo.trim().length < 5

  return (
    <Modal titulo={`Formalização ${f.numero}/${f.versao} — ${f.marca ?? ''} (${f.tipo_documento})`}
      onFechar={fechar} largo>
      {erro && <div className="erro" role="alert">{erro}</div>}
      {ok && <div className="ok" role="status">{ok}</div>}

      <div className="resumo-documento">
        <div><span className="rotulo">Estado</span><Estado e={f.estado} /></div>
        <div><span className="rotulo">Valor líquido</span><strong>{brl(f.valor_liquido)}</strong></div>
        <div><span className="rotulo">Margem</span><strong className={abaixoMinima ? 'debito' : undefined}>{num(f.margem_percentual, 2)}%</strong>
          {d.fluxo?.margem_minima != null && <small> mínima {d.fluxo.margem_minima}%</small>}</div>
        <div><span className="rotulo">Origem</span>{f.origem}</div>
        <div><span className="rotulo">Dossiê</span>{f.dossie_id}</div>
      </div>

      <LinhaEtapas estado={f.estado} />

      <div className="proxima-acao">
        <div className="bloco-titulo">Próxima ação</div>
        <p>{PROXIMO_PASSO[f.estado] ?? 'Acompanhe o andamento nas abas abaixo.'}</p>
        {validacao?.bloqueios?.length > 0 && (
          <div className="erro" style={{ marginBottom: 8 }}><strong>O que impede de avançar</strong>
            <ul>{validacao.bloqueios.map((b: string) => <li key={b}>{b}</li>)}</ul></div>
        )}
        {validacao?.avisos?.length > 0 && (
          <div className="aviso" style={{ marginBottom: 8 }}><strong>Atenção</strong>
            <ul>{validacao.avisos.map((a: string) => <li key={a}>{a}</li>)}</ul></div>
        )}
        <div className="botoes" style={{ justifyContent: 'flex-start', marginTop: 4 }}>
          {['RASCUNHO', 'DEVOLVIDA'].includes(f.estado) &&
            <button className="primario" onClick={() => chamar(`${base}/enviar`, undefined, 'Enviada para conferência')}>
              Enviar para conferência</button>}
          {f.estado === 'EM_CONFERENCIA' && <>
            <button className="primario" onClick={() => chamar(`${base}/conferir`, { documentacao_ok: true }, 'Conferida')}>
              Conferir (documentação ok)</button>
            <button onClick={() => chamar(`${base}/conferir`, { documentacao_ok: false }, 'Aguardando documentação')}>
              Falta documentação</button>
          </>}
          {f.estado === 'AGUARDANDO_DOCUMENTACAO' &&
            <button className="primario" onClick={() => chamar(`${base}/documentacao`, {}, 'Documentação recebida')}>
              Documentação recebida</button>}
          {f.estado === 'APROVACAO_COMERCIAL' &&
            <button className="primario" onClick={() => chamar(`${base}/aprovar-comercial`, {}, 'Aprovada no comercial')}>
              Aprovar comercial</button>}
          {f.estado === 'APROVACAO_FINANCEIRA' && <>
            <button className="primario" onClick={() => chamar(`${base}/aprovar-financeira`, { entrada_confirmada: true }, 'Liberada no financeiro')}>
              Liberar financeiro (entrada confirmada)</button>
            <button onClick={() => chamar(`${base}/aprovar-financeira`, {}, 'Liberada no financeiro')}>
              Liberar sem entrada</button>
          </>}
          {f.estado === 'AGUARDANDO_ASSINATURA' &&
            <button className="primario" onClick={() => chamar(`${base}/assinar`, {}, 'Contrato assinado')}>
              Registrar assinatura</button>}
          {['REVISAO_TECNICA', 'LIBERADA', 'EM_SUPRIMENTOS'].includes(f.estado) &&
            <button className="primario" onClick={() => chamar(`${base}/liberar-producao`, undefined, 'Produção liberada')}>
              Liberar produção/suprimentos</button>}
          {['LIBERADA', 'EM_SUPRIMENTOS'].includes(f.estado) && <>
            <button onClick={() => chamar(`${base}/reservar`, undefined, 'Itens reservados')}>Reservar estoque</button>
            <button onClick={() => chamar(`${base}/pedido-venda`, {}, 'Pedido de venda gerado')}>
              Gerar pedido de venda</button>
          </>}
        </div>
      </div>

      <div className="abas" role="tablist" aria-label="Seções da formalização">
        {ABAS.map(([k, nome]) => (
          <button key={k} role="tab" aria-selected={aba === k} className={aba === k ? 'ativa' : ''} onClick={() => setAba(k)}>{nome}</button>
        ))}
      </div>

      {aba === 'fluxo' && (
        <>
          <p className="muted" style={{ marginTop: 0 }}>Caminho da marca: {(d.fluxo?.caminho ?? []).join(' → ') || '—'}</p>
          <div className="botoes" style={{ justifyContent: 'flex-start', marginTop: 0 }}>
            {!['RASCUNHO', 'CANCELADA', 'DISTRATADA', 'REPROVADA'].includes(f.estado) &&
              <button onClick={() => chamar(`${base}/titulos`, undefined, 'Títulos vinculados')}>Vincular títulos</button>}
            {f.estado !== 'RASCUNHO' &&
              <button onClick={() => chamar(`${base}/comissoes/apurar?gatilho=FORMALIZACAO`, undefined, 'Comissões apuradas')}>
                Apurar comissões</button>}
          </div>

          {d.revisoes.length > 0 && (
            <>
              <h2 style={{ marginTop: 16 }}>Revisão técnica dos ambientes</h2>
              <div className="tabela">
                <table>
                  <thead><tr><th>#</th><th>Ambiente</th><th>Situação</th><th>Divergências</th>
                    <th>Exige aditivo</th><th><span className="sr-only">Ações</span></th></tr></thead>
                  <tbody>
                    {d.revisoes.map(r => (
                      <tr key={r.id}>
                        <td>{r.id}</td><td>{r.ambiente_id ?? '—'}</td><td><Estado e={r.situacao} /></td>
                        <td style={{ whiteSpace: 'normal' }}>{r.divergencias ?? '—'}</td>
                        <td>{r.exige_aditivo ? (r.aditivo_id ? `aditivo ${r.aditivo_id}` : 'sim') : 'não'}</td>
                        <td className="acoes">
                          {r.situacao !== 'APROVADA' && <button className="pequeno primario"
                            onClick={() => chamar(`/comercial/revisoes/${r.id}/concluir`,
                              { situacao: 'APROVADA' }, 'Revisão aprovada')}>Aprovar</button>}
                          {r.exige_aditivo && !r.aditivo_id && <button className="pequeno"
                            onClick={() => chamar(`${base}/aditivo?revisao_id=${r.id}`,
                              { motivo: 'Divergência apontada na revisão técnica' }, 'Aditivo criado')}>
                            Gerar aditivo</button>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {['LIBERADA', 'EM_SUPRIMENTOS', 'EM_EXPEDICAO', 'EM_ENTREGA', 'EM_MONTAGEM'].includes(f.estado) && (
            <details className="secao" open={f.estado === 'EM_SUPRIMENTOS'}>
              <summary>Pedido ao fornecedor / fábrica</summary>
              <div className="form">
                <label className="span1">Item<input type="number" min={1} value={pedidoForn.item}
                  onChange={e => setPedidoForn({ ...pedidoForn, item: Number(e.target.value) })} /></label>
                <label className="span1">Quantidade<input type="number" value={pedidoForn.quantidade}
                  onChange={e => setPedidoForn({ ...pedidoForn, quantidade: Number(e.target.value) })} /></label>
                <label className="span1">Onde o pedido é feito
                  <select value={pedidoForn.sistema_dono} onChange={e => setPedidoForn({ ...pedidoForn, sistema_dono: e.target.value })}>
                    <option value="ERP">ERP (gera OC no Compras)</option>{['FOCCO', 'FORNECEDOR', 'OUTRO'].map(s => <option key={s}>{s}</option>)}
                  </select></label>
                <label className="span1">Previsão<input type="date" value={pedidoForn.previsao}
                  onChange={e => setPedidoForn({ ...pedidoForn, previsao: e.target.value })} /></label>
                <label className="span2">Fornecedor/fábrica
                  <select value={pedidoForn.fornecedor_id} onChange={e => setPedidoForn({ ...pedidoForn, fornecedor_id: e.target.value })}>
                    <option value="">o do item</option>{fornecedores.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}
                  </select></label>
                {pedidoForn.sistema_dono === 'ERP' ? <>
                  <label className="span1">Condição de pagamento
                    <select value={pedidoForn.condicao_pagamento_id} onChange={e => setPedidoForn({ ...pedidoForn, condicao_pagamento_id: e.target.value })}>
                      <option value="">Selecione…</option>{condicoesPag.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}
                    </select></label>
                  <label className="span1">Preço unitário<input type="number" value={pedidoForn.preco_unitario} placeholder="custo do item"
                    onChange={e => setPedidoForn({ ...pedidoForn, preco_unitario: e.target.value })} /></label>
                </> : <label className="span2">Número do pedido no {pedidoForn.sistema_dono}<input value={pedidoForn.identificador}
                  onChange={e => setPedidoForn({ ...pedidoForn, identificador: e.target.value })} /></label>}
              </div>
              <div className="botoes">
                <button className="primario" onClick={() => chamar(`${base}/pedido-fornecedor`, {
                  item: pedidoForn.item, quantidade: pedidoForn.quantidade, sistema_dono: pedidoForn.sistema_dono,
                  identificador: pedidoForn.identificador || null, previsao: pedidoForn.previsao || null,
                  fornecedor_id: pedidoForn.fornecedor_id ? Number(pedidoForn.fornecedor_id) : null,
                  condicao_pagamento_id: pedidoForn.condicao_pagamento_id ? Number(pedidoForn.condicao_pagamento_id) : null,
                  preco_unitario: pedidoForn.preco_unitario ? Number(pedidoForn.preco_unitario) : null,
                }, pedidoForn.sistema_dono === 'ERP' ? 'Ordem de compra emitida no Compras' : 'Pedido registrado')}>
                  {pedidoForn.sistema_dono === 'ERP' ? 'Emitir ordem de compra' : 'Registrar pedido'}</button>
              </div>
            </details>
          )}

          <details className="secao" open={f.estado === 'AGUARDANDO_ASSINATURA'}>
            <summary>Contrato</summary>
            <div className="form">
              <label className="span1">Número<input value={contrato.numero}
                onChange={e => setContrato({ ...contrato, numero: e.target.value })} /></label>
              <label className="span1">Modelo<input value={contrato.modelo}
                onChange={e => setContrato({ ...contrato, modelo: e.target.value })} /></label>
              <label className="span1">Dono do contrato
                <select value={contrato.sistema_dono}
                  onChange={e => setContrato({ ...contrato, sistema_dono: e.target.value })}>
                  {['ERP', 'FOCCO', 'SALESFORCE', 'OUTRO'].map(s => <option key={s}>{s}</option>)}
                </select></label>
              <label className="span1">Assinantes<input value={contrato.assinantes}
                onChange={e => setContrato({ ...contrato, assinantes: e.target.value })} /></label>
            </div>
            <div className="botoes">
              {!contrato.numero.trim() && <span className="muted" style={{ marginRight: 'auto' }}>Informe o número para registrar.</span>}
              <button disabled={!contrato.numero.trim()}
                onClick={() => chamar(`${base}/contrato`, contrato, 'Contrato registrado')}>
                Registrar contrato</button>
            </div>
          </details>

          <details className="secao">
            <summary>Cancelar, distratar ou gerar aditivo</summary>
            <div className="form">
              <label className="span2">Motivo<input value={motivo}
                onChange={e => setMotivo(e.target.value)} aria-describedby={`motivo-ajuda-${id}`} /></label>
              <label className="span2">Autorização (quando há pedido na fábrica)
                <input value={autorizacao} onChange={e => setAutorizacao(e.target.value)} /></label>
            </div>
            <div className="botoes">
              <span id={`motivo-ajuda-${id}`} className="muted" style={{ marginRight: 'auto' }}>
                {motivoCurto ? 'Escreva o motivo (mínimo de 5 caracteres) para habilitar as ações.' : 'Cancelamento e distrato encerram a formalização.'}</span>
              <button className="perigo" disabled={motivoCurto}
                onClick={() => chamar(`${base}/cancelar`, { motivo, autorizacao: autorizacao || null },
                  'Formalização cancelada')}>Cancelar</button>
              <button className="perigo" disabled={motivoCurto}
                onClick={() => chamar(`${base}/distratar`, { motivo }, 'Distrato registrado')}>Distratar</button>
              <button disabled={motivoCurto}
                onClick={() => chamar(`${base}/aditivo`, { motivo }, 'Aditivo criado')}>Gerar aditivo</button>
            </div>
          </details>
        </>
      )}

      {aba === 'itens' && (
        <div className="tabela">
          <table>
            <thead><tr><th>#</th><th>Ambiente</th><th>Descrição</th><th className="num">Qtd.</th>
              <th>Un.</th><th className="num">Total</th><th className="num">Margem</th><th>Atendimento</th>
              <th className="num">Reserv.</th><th className="num">Compr.</th><th className="num">Entreg.</th>
              <th className="num">Aceito</th><th>Previsão</th></tr></thead>
            <tbody>
              {d.itens.map(i => (
                <tr key={i.item}>
                  <td>{i.item}</td><td>{i.ambiente_id ?? '—'}</td>
                  <td style={{ whiteSpace: 'normal' }}>{i.descricao}</td>
                  <td className="num">{num(i.quantidade, 2)}</td><td>{i.unidade}</td>
                  <td className="num">{brl(i.valor_total)}</td>
                  <td className="num">{num(i.margem_percentual, 2)}%</td>
                  <td>{i.origem_atendimento}</td>
                  <td className="num">{num(i.reservada, 2)}</td><td className="num">{num(i.comprada, 2)}</td>
                  <td className="num">{num(i.entregue, 2)}</td><td className="num">{num(i.aceita, 2)}</td>
                  <td>{dataBR(i.previsao_entrega)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {d.itens.length === 0 && <div className="vazio">Nenhum item.</div>}
        </div>
      )}

      {aba === 'timeline' && (
        d.timeline.length ? (
          <ol className="linha-do-tempo">
            {d.timeline.map((e, i) => (
              <li key={i}>
                <div><strong>{e.etapa}</strong> <span className="muted">· {e.setor} · {e.data ? new Date(e.data).toLocaleString('pt-BR') : '—'}</span>
                  {' '}<Estado e={e.estado} /></div>
                {e.informacao && <div className="muted" style={{ whiteSpace: 'pre-wrap' }}>{e.informacao}</div>}
              </li>
            ))}
          </ol>
        ) : <div className="vazio">Nada registrado ainda.</div>
      )}

      {aba === 'documentos' && (
        <div className="tabela">
          <table>
            <thead><tr><th>Tipo</th><th>Dono</th><th>Identificador</th><th className="num">Valor</th>
              <th>Data</th><th>Situação</th></tr></thead>
            <tbody>
              {d.documentos.map((doc, i) => (
                <tr key={i}>
                  <td>{doc.tipo}</td>
                  <td><span className={`status ${doc.sistema_dono === 'ERP' ? 'FATURADO' : 'EM_APROVACAO'}`}>
                    {doc.sistema_dono}</span></td>
                  <td>{doc.identificador}</td>
                  <td className="num">{doc.valor ? brl(doc.valor) : '—'}</td>
                  <td>{dataBR(doc.data)}</td><td>{doc.situacao ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {d.documentos.length === 0 && <div className="vazio">Nenhum documento vinculado.</div>}
        </div>
      )}

      {aba === 'pendencias' && (
        <div className="tabela">
          <table>
            <thead><tr><th>Setor</th><th>Tipo</th><th>Descrição</th><th>Próxima ação</th>
              <th>Criticidade</th><th>Estado</th></tr></thead>
            <tbody>
              {d.pendencias.map((p, i) => (
                <tr key={i}>
                  <td>{p.setor}</td><td>{p.tipo}</td>
                  <td style={{ whiteSpace: 'normal' }}>{p.descricao}</td>
                  <td style={{ whiteSpace: 'normal' }}>{p.proxima_acao ?? '—'}</td>
                  <td><Estado e={p.criticidade} /></td><td>{p.estado}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {d.pendencias.length === 0 && <div className="vazio">Sem pendências.</div>}
        </div>
      )}

      {aba === 'execucao' && (
        <>
          <div className="form">
            <label className="span1">Tipo
              <select value={agendamento.tipo}
                onChange={e => setAgendamento({ ...agendamento, tipo: e.target.value })}>
                {['ENTREGA', 'MONTAGEM', 'INSTALACAO', 'RETIRADA', 'ASSISTENCIA'].map(t => <option key={t}>{t}</option>)}
              </select></label>
            <label className="span1">Etapa
              <input type="number" min={1} value={agendamento.etapa}
                onChange={e => setAgendamento({ ...agendamento, etapa: Number(e.target.value) })} /></label>
            <label className="span1">Data prevista
              <input type="date" value={agendamento.data_prevista}
                onChange={e => setAgendamento({ ...agendamento, data_prevista: e.target.value })} /></label>
            <label className="span1">Janela
              <input value={agendamento.janela}
                onChange={e => setAgendamento({ ...agendamento, janela: e.target.value })} /></label>
            <label className="span2">Prestador / transportadora
              <input value={agendamento.prestador}
                onChange={e => setAgendamento({ ...agendamento, prestador: e.target.value })} /></label>
          </div>
          <div className="botoes">
            <button className="primario" onClick={() => chamar(
              agendamento.tipo === 'ASSISTENCIA' ? `${base}/assistencia` : `${base}/agendamentos`,
              agendamento, 'Agendado')}>Agendar</button>
          </div>
          <div className="tabela">
            <table>
              <thead><tr><th>#</th><th>Tipo</th><th>Etapa</th><th>Prevista</th><th>Executada</th>
                <th>Situação</th><th>Aceite</th><th>Ocorrência</th><th><span className="sr-only">Ações</span></th></tr></thead>
              <tbody>
                {d.execucoes.map(e => (
                  <tr key={e.id}>
                    <td>{e.id}</td><td>{e.tipo}</td><td>{e.etapa}</td>
                    <td>{dataBR(e.data_prevista)}</td><td>{dataBR(e.data_execucao)}</td>
                    <td><Estado e={e.situacao} /></td><td>{e.aceite_cliente ?? '—'}</td>
                    <td style={{ whiteSpace: 'normal' }}>{e.ocorrencia ?? '—'}</td>
                    <td className="acoes">
                      {e.situacao === 'AGENDADA' && <button className="pequeno" onClick={() => chamar(
                        `/comercial/execucoes/${e.id}/executar`,
                        { itens: d.itens.map(i => ({ item: i.item,
                          quantidade_entregue: i.quantidade - i.entregue,
                          quantidade_aceita: i.quantidade - i.entregue })) }, 'Execução registrada')}>
                        Executar tudo</button>}
                      {e.situacao === 'EXECUTADA' && <button className="pequeno primario" onClick={() => chamar(
                        `/comercial/execucoes/${e.id}/aceite`,
                        { aceite_cliente: 'Cliente' }, 'Aceite registrado')}>Aceite</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {d.execucoes.length === 0 && <div className="vazio">Nenhuma execução agendada.</div>}
          </div>
        </>
      )}

      {aba === 'comissoes' && (
        <div className="tabela">
          <table>
            <thead><tr><th>Papel</th><th>Participante</th><th className="num">%</th>
              <th className="num">Previsto</th><th className="num">Apurado</th><th>Estado</th></tr></thead>
            <tbody>
              {d.participantes.map((p, i) => (
                <tr key={i}>
                  <td>{p.papel}</td><td>{p.nome}</td><td className="num">{num(p.percentual, 2)}</td>
                  <td className="num">{brl(p.previsto)}</td><td className="num">{brl(p.apurado)}</td>
                  <td>{p.estado}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {d.participantes.length === 0 && <div className="vazio">Nenhum participante elegível.</div>}
        </div>
      )}
    </Modal>
  )
}

// ---- orçamentos externos (Salesforce / Focco) ---------------------------------------

const EXEMPLO = JSON.stringify({
  externalQuoteId: 'FOCCO-Q-1001', versao: '1', externalProjectId: 'PRJ-77',
  externalAccountId: 'ACC-55', clienteDocumento: '11444777000161', clienteNome: 'Construtora Alfa Ltda',
  marca: 'BONTEMPO', vendedorExterno: 'Vendedor Focco', valorTotal: 38000,
  projeto: 'Apartamento Jardins', parcelas: 10, valorEntrada: 11400,
  ambientes: [{ externalId: 'AMB-1', nome: 'Cozinha', areaM2: 18 }],
  itens: [{ externalLineId: 'L1', sku: 'CIM50', descricao: 'Cozinha planejada', quantidade: 1,
            precoTabela: 40000, precoNegociado: 38000, custo: 22000, ambienteExternalId: 'AMB-1',
            origemAtendimento: 'FABRICA' }],
  documentos: [{ tipo: 'CONTRATO', identificador: 'CT-FOCCO-5001', valor: 38000, situacao: 'ASSINADO' },
               { tipo: 'TITULO', identificador: 'TIT-FOCCO-1', valor: 11400 }],
}, null, 2)

export function OrcamentosExternos() {
  const [lista, setLista] = useState<any[]>([])
  const [origem, setOrigem] = useState('FOCCO')
  const [payload, setPayload] = useState(EXEMPLO)
  const [condicoes, setCondicoes] = useState<any[]>([])
  const [condicao, setCondicao] = useState<number | ''>('')
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')

  const carregar = useCallback(() => {
    api<any[]>('/comercial/orcamentos-externos').then(setLista).catch(e => setErro(e.message))
  }, [])

  useEffect(() => {
    carregar()
    api<any[]>('/cadastros/condicoes-pagamento').then(c => { setCondicoes(c); if (c[0]) setCondicao(c[0].id) })
      .catch(() => undefined)
  }, [carregar])

  const importar = async (sincronizar = false) => {
    try {
      setErro(''); setOk('')
      const corpo = { origem, payload: JSON.parse(payload) }
      const r = await api<any>(`/comercial/orcamentos-externos${sincronizar ? '/sincronizar' : ''}`,
        { body: corpo })
      setOk(sincronizar
        ? `Sincronizado: ${r.acao}${r.formalizacao_id ? ` (formalização ${r.formalizacao_id})` : ''}`
        : `Orçamento ${r.reaproveitado ? 'já existia' : 'importado'} · ${r.sync_status}`
          + (r.pendencias_cadastro ? ` · pendências: ${r.pendencias_cadastro}` : ''))
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  const rascunho = async (id: number) => {
    try {
      setErro(''); setOk('')
      const r = await api<any>(`/comercial/orcamentos-externos/${id}/rascunho`,
        { body: { condicao_pagamento_id: condicao || null } })
      setOk(`Rascunho criado: formalização ${r.formalizacao.numero}/${r.formalizacao.versao}`)
      carregar()
    } catch (e: any) { setErro(e.message) }
  }

  return (
    <>
      <div className="topo"><h1>Orçamentos do Salesforce e do Focco</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {ok && <div className="ok">{ok}</div>}
      <p className="muted">
        A Central recebe a negociação e cria o rascunho sem redigitação. O que falta de cadastro vira
        pendência; contrato e títulos que já existem na origem entram como vínculo, não como documento novo.
      </p>
      <div className="filtros">
        <label>Origem
          <select value={origem} onChange={e => setOrigem(e.target.value)}>
            {['FOCCO', 'SALESFORCE', 'OUTRO'].map(o => <option key={o}>{o}</option>)}
          </select>
        </label>
        <label>Condição de pagamento do rascunho
          <select value={condicao} onChange={e => setCondicao(Number(e.target.value))}>
            {condicoes.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}
          </select>
        </label>
        <button className="primario" onClick={() => importar(false)}>Importar orçamento</button>
        <button onClick={() => importar(true)}>Sincronizar nova versão</button>
      </div>
      <label className="campo">Payload da origem (JSON)
        <textarea className="sql" rows={12} value={payload} onChange={e => setPayload(e.target.value)} />
      </label>

      <h2 style={{ marginTop: 16 }}>Orçamentos recebidos</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>#</th><th>Origem</th><th>Orçamento</th><th>Versão</th><th>Cliente</th>
            <th className="num">Valor</th><th>Sincronização</th><th>Pendências de cadastro</th>
            <th>Formalização</th><th></th></tr></thead>
          <tbody>
            {lista.map(o => (
              <tr key={o.id}>
                <td>{o.id}</td><td>{o.origem}</td><td>{o.external_quote_id}</td><td>{o.versao}</td>
                <td>{o.cliente_id ?? '—'}</td><td className="num">{brl(o.valor_total)}</td>
                <td><Marca_ e={o.sync_status} /></td>
                <td style={{ whiteSpace: 'normal' }}>{o.pendencias_cadastro ?? '—'}</td>
                <td>{o.formalizacao_id ?? '—'}</td>
                <td className="acoes">
                  {!o.formalizacao_id && <button className="pequeno primario" onClick={() => rascunho(o.id)}>
                    Criar rascunho</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {lista.length === 0 && <div className="vazio">Nenhum orçamento importado.</div>}
      </div>
    </>
  )
}

// ---- marcas e fluxos ----------------------------------------------------------------

export function Marcas() {
  const [marcas, setMarcas] = useState<Marca[]>([])
  const [fluxos, setFluxos] = useState<any[]>([])
  const [regra, setRegra] = useState<any | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => {
    api<Marca[]>('/comercial/marcas').then(setMarcas).catch(e => setErro(e.message))
    api<any[]>('/comercial/fluxos').then(setFluxos).catch(e => setErro(e.message))
  }, [])

  return (
    <>
      <div className="topo"><h1>Marcas e fluxos operacionais</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        Cada linha de negócio tem o seu caminho: revestimento confere caixa, lote e tonalidade; planejados
        passam por revisão técnica antes da fábrica; sob medida exige medição e medidas aprovadas.
      </p>

      <h2>Marcas do grupo</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Código</th><th>Nome</th><th>Fluxo</th><th>Empresa</th>
            <th className="num">Margem mínima</th><th>Ativo</th><th></th></tr></thead>
          <tbody>
            {marcas.map(m => (
              <tr key={m.id}>
                <td>{m.codigo}</td><td>{m.nome}</td><td>{m.fluxo}</td><td>{m.coligada_id}</td>
                <td className="num">{m.margem_minima != null ? `${num(m.margem_minima, 2)}%` : '—'}</td>
                <td>{m.ativo ? 'sim' : 'não'}</td>
                <td className="acoes"><button className="pequeno"
                  onClick={() => api(`/comercial/marcas/${m.id}/fluxo`).then(setRegra)
                    .catch(e => setErro(e.message))}>Ver fluxo</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {regra && (
        <div className="card" style={{ marginTop: 12 }}>
          <strong>{regra.marca} — {regra.nome}</strong>
          <p className="muted">{regra.caminho.join(' → ')}</p>
          <div className="chips">
            {Object.entries(regra).filter(([k, v]) => k.startsWith('exige') || k.startsWith('entrada')
              || k.startsWith('permite')).map(([k, v]) => (
              <span key={k} className={`chip${v ? ' on' : ''}`}>{k.replaceAll('_', ' ')}</span>))}
          </div>
          <p className="muted">Setores: {regra.setores.join(', ')} · margem mínima {regra.margem_minima}%</p>
        </div>
      )}

      <h2 style={{ marginTop: 20 }}>Fluxos por linha de negócio</h2>
      <div className="tabela">
        <table>
          <thead><tr><th>Fluxo</th><th>Caminho principal</th><th>Setores</th>
            <th className="num">Margem mínima</th></tr></thead>
          <tbody>
            {fluxos.map(f => (
              <tr key={f.codigo}>
                <td>{f.nome}</td>
                <td style={{ whiteSpace: 'normal' }}>{f.caminho.join(' → ')}</td>
                <td style={{ whiteSpace: 'normal' }}>{f.setores.join(', ')}</td>
                <td className="num">{f.margem_minima}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
